#!/usr/bin/env python3
"""
osintscanner_targeted_v2.py

Version con:
 - -t --target      : dominio/subdominio concreto (busqueda 'site:target ...')
 - -l --lookup      : palabra/argumento para búsqueda global (ej: -l example.com -q "password" -> "example.com password")
 - -T --targets-file: fichero con lista de targets (uno por linea) (equivalente a multiples -t)
 
 REQUISITO: Debe proporcionarse exactamente una de: -t, -l, -T
 Si no se cumple se muestra error + ejemplo.
 
 Ejemplos de uso (tambien aparecen con -h):
 1) Buscar en dominio concreto:
    python3 osintscanner_targeted_v2.py -t example.com -q "filetype:pdf confidential" -e google

 2) Buscar palabra/argumento en el motor (no restringido al site):
    python3 osintscanner_targeted_v2.py -l example.com -q "password" -e bing

 3) Usar fichero de targets:
    python3 osintscanner_targeted_v2.py -T targets.txt -q "filetype:env DB_PASSWORD" -e google --save out.csv
"""

import argparse
import csv
import logging
import os
import sys
import time
import random
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

# --- Config logging
logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')
logger = logging.getLogger("osintscanner")

# --- Defaults
DEFAULT_UA = 'Mozilla/5.0 (X11; Ubuntu; Linux x86_64; rv:71.0) Gecko/20100101 Firefox/71.0'
REQUEST_TIMEOUT = 8  # segundos
USER_AGENTS_SAMPLE = [
    DEFAULT_UA,
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/114.0.5735.199 Safari/537.36',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/14.0 Safari/605.1.15',
]

# --- Helpers
def get_parser():
    epilog = """EJEMPLOS:
 1) Buscar en dominio concreto:
    python3 osintscanner_targeted_v2.py -t example.com -q "filetype:pdf confidential" -e google

 2) Buscar palabra/argumento en el motor (no restringido al site):
    python3 osintscanner_targeted_v2.py -l example.com -q "password" -e bing

 3) Usar fichero de targets:
    python3 osintscanner_targeted_v2.py -T targets.txt -q "filetype:env DB_PASSWORD" -e google --save out.csv
"""
    p = argparse.ArgumentParser(
        description='OSINT Scanner - targeted v2',
        epilog=epilog,
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument('-q', '--query', required=False, help='Search query / dork (use {target} if you want substitution)')
    p.add_argument('-e', '--engine', choices=['google', 'bing'], required=False, help='Search engine')
    p.add_argument('-p', '--pages', type=int, default=1, help='Number of pages to fetch (default 1)')
    p.add_argument('-n', '--threads', type=int, default=2, help='Number of worker threads (default 2)')
    p.add_argument('--save', metavar='OUT.csv', help='Save results to CSV file')
    p.add_argument('--user-agent', default=DEFAULT_UA, help='Custom User-Agent string')
    p.add_argument('--rotate-ua', action='store_true', help='Rotate UA from a small internal list (optional)')
    p.add_argument('--realistic-headers', action='store_true', help='Use additional realistic headers (optional)')
    # Targets / lookup
    group = p.add_mutually_exclusive_group(required=False)
    group.add_argument('-t', '--target', help='Single target domain or subdomain (search restricted to site:target)')
    group.add_argument('-l', '--lookup', help='Lookup term/word to include in the query (search global, e.g. -l example.com -q "password")')
    group.add_argument('-T', '--targets-file', help='File with list of targets (one per line)')
    return p

def parser_error_examples(parser, message):
    # Mensaje de error más explicativo con ejemplo
    msg = f"{message}\n\nEjemplo rapido: python3 {os.path.basename(sys.argv[0])} -t example.com -q \"filetype:env DB_PASSWORD\" -e google\nUsa -h para más ejemplos."
    parser.error(msg)

def safe_get(session, url, params=None, headers=None, timeout=REQUEST_TIMEOUT):
    try:
        r = session.get(url, params=params, headers=headers, timeout=timeout)
        r.raise_for_status()
        return r
    except requests.exceptions.RequestException as e:
        logger.debug("Request failed: %s %s", url, e)
        return None

def parse_google(html):
    soup = BeautifulSoup(html, 'html.parser')
    results = []
    for a in soup.select('div.yuRUbf > a[href]'):
        href = a.get('href')
        if href:
            results.append(href)
    if not results:
        for a in soup.select('a[href]'):
            href = a.get('href')
            if href and href.startswith('http'):
                results.append(href)
    return results

def parse_bing(html):
    soup = BeautifulSoup(html, 'html.parser')
    results = []
    for li in soup.select('li.b_algo'):
        a = li.find('a', href=True)
        if a and a['href'].startswith('http'):
            results.append(a['href'])
    if not results:
        for c in soup.find_all('cite'):
            text = c.get_text(strip=True)
            if text:
                if not text.startswith('http'):
                    text = 'http://' + text
                results.append(text)
    return results

def fetch_page(session, engine, query, page, ua, rotate_ua=False, realistic_headers=False):
    headers = {}
    if rotate_ua:
        headers['User-Agent'] = random.choice(USER_AGENTS_SAMPLE)
    else:
        headers['User-Agent'] = ua

    if realistic_headers:
        # algunos headers adicionales que hacen la request "más realista"
        headers.update({
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Referer': 'https://www.google.com/',
        })

    if engine == 'google':
        url = 'https://www.google.com/search'
        params = {'q': query, 'start': page * 10}
    else:
        url = 'https://www.bing.com/search'
        params = {'q': query, 'first': page * 10 + 1}
    resp = safe_get(session, url, params=params, headers=headers)
    if not resp:
        return []
    html = resp.text
    return parse_google(html) if engine == 'google' else parse_bing(html)

def sanitize_url(u):
    if not u:
        return None
    u = u.strip()
    if u.startswith('//'):
        u = 'http:' + u
    if not urlparse(u).scheme:
        u = 'http://' + u
    return u

def load_targets(file_path):
    if not os.path.exists(file_path):
        logger.error("Targets file not found: %s", file_path)
        sys.exit(1)
    with open(file_path, 'r', encoding='utf-8') as f:
        lines = [l.strip() for l in f if l.strip()]
    if not lines:
        logger.error("Targets file is empty: %s", file_path)
        sys.exit(1)
    return lines

def run_for_single_query(session, query, engine, pages, threads, ua, rotate_ua=False, realistic_headers=False, delay_between_pages=0.3):
    """Ejecuta una query sin targets iterables (ej: -l usage). Retorna lista de URLs."""
    results = []
    seen = set()
    with ThreadPoolExecutor(max_workers=threads) as ex:
        futures = {ex.submit(fetch_page, session, engine, query, p, ua, rotate_ua, realistic_headers): p for p in range(pages)}
        for fut in as_completed(futures):
            try:
                page_results = fut.result()
            except Exception as e:
                logger.warning("Worker exception: %s", e)
                continue
            for u in page_results:
                su = sanitize_url(u)
                if not su or su in seen:
                    continue
                seen.add(su)
                results.append(su)
                logger.info("[+] %s", su)
            time.sleep(delay_between_pages)
    logger.info("Query -> %d unique URLs", len(results))
    return results

def run_for_target(session, target, base_query, engine, pages, threads, ua, rotate_ua=False, realistic_headers=False, delay_between_pages=0.3):
    """Ejecuta busqueda para un target (equivalente a -t)."""
    if '{target}' in base_query:
        query = base_query.replace('{target}', target)
    else:
        # Si se pasó base_query, lo anclamos con site:target para restringir
        query = f"site:{target} {base_query}"
    logger.info("Target: %s | Query: %s", target, query)
    results = []
    seen = set()
    with ThreadPoolExecutor(max_workers=threads) as ex:
        futures = {ex.submit(fetch_page, session, engine, query, p, ua, rotate_ua, realistic_headers): p for p in range(pages)}
        for fut in as_completed(futures):
            try:
                page_results = fut.result()
            except Exception as e:
                logger.warning("Error fetching for target %s: %s", target, e)
                continue
            for u in page_results:
                su = sanitize_url(u)
                if not su or su in seen:
                    continue
                seen.add(su)
                results.append(su)
                logger.info("[+] %s", su)
            time.sleep(delay_between_pages)
    logger.info("Target %s -> %d unique URLs", target, len(results))
    return results

def main():
    parser = get_parser()
    opts = parser.parse_args()

    # VALIDACIONES: exigir exactamente una de -t, -l, -T
    provided = sum(bool(x) for x in (opts.target, opts.lookup, opts.targets_file))
    if provided == 0:
        parser_error_examples(parser, "No se ha especificado objetivo. Debes pasar -t <target> (sitio), -l <lookup> (palabra) o -T <fichero targets>.")
    if provided > 1:
        parser_error_examples(parser, "Solo se permite una de estas opciones: -t, -l, -T. No mezcles varias.")

    if not opts.engine:
        parser_error_examples(parser, "Falta -e/--engine (google o bing).")

    if not opts.query:
        parser_error_examples(parser, "Falta -q/--query (tu dork/query).")

    # Preparar lista de targets o lookup
    # Caso: -t -> targets = [target], cada target usará site:target + query
    # Caso: -T -> targets = load_targets(...)
    # Caso: -l -> special mode: hacemos una query global basada en "lookup + query"
    all_results = []

    with requests.Session() as session:
        # Podemos establecer UA global si no rota; si rota, dejamos por-llamada
        if not opts.rotate_ua:
            session.headers.update({'User-Agent': opts.user_agent})
        # Si realistic headers y no rotate, añadirlos globalmente (opcional)
        if opts.realistic_headers and not opts.rotate_ua:
            session.headers.update({
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                'Accept-Language': 'en-US,en;q=0.5',
                'Accept-Encoding': 'gzip, deflate, br',
                'Connection': 'keep-alive',
                'Referer': 'https://www.google.com/',
            })

        # Modo lookup (-l): se arma query = "<lookup> <query>" y se ejecuta UNA búsqueda (puede paginar)
        if opts.lookup:
            composed_query = f"{opts.lookup} {opts.query}".strip()
            logger.info("Lookup mode: composed query -> %s", composed_query)
            urls = run_for_single_query(session, composed_query, opts.engine, opts.pages, opts.threads,
                                        opts.user_agent, rotate_ua=opts.rotate_ua, realistic_headers=opts.realistic_headers)
            for u in urls:
                all_results.append((opts.lookup, u))

        else:
            # Modo target(s): -t o -T
            targets = [opts.target] if opts.target else load_targets(opts.targets_file)
            for tgt in targets:
                tgt, urls = run_for_target(session, tgt, opts.query, opts.engine, opts.pages, opts.threads,
                                           opts.user_agent, rotate_ua=opts.rotate_ua, realistic_headers=opts.realistic_headers)
                for u in urls:
                    all_results.append((tgt, u))

    # Guardar CSV si se solicitó
    if opts.save:
        try:
            with open(opts.save, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(['target_or_lookup', 'url', 'query', 'engine'])
                for tgt, u in all_results:
                    writer.writerow([tgt, u, opts.query, opts.engine])
            logger.info("Saved results to %s", opts.save)
        except Exception as e:
            logger.error("Error saving CSV: %s", e)

if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print("\nExiting.")
        sys.exit(0)
