# Osint-Scanner

**Versión:** 1.0.0  
**Fichero principal:** `n/a`

---

## Introduction

`osintscanner_targeted_v2` es una herramienta ligera en Python diseñada para realizar búsquedas OSINT (motor de búsqueda) orientadas y parametrizables. Facilita ejecutar dorks/queries contra un motor (Google o Bing), con soporte para:

- Búsqueda restringida a un dominio/subdominio concreto (`-t`).
- Búsqueda global combinando un término de interés (`-l`) con una query (útil cuando quieres combinar una marca/nombre con un dork sin limitar al `site:`).
- Procesado de múltiples targets desde un fichero (`-T`).
- Opciones de control: páginas a recuperar, threads, exportar resultados a CSV, rotación de User-Agent y cabeceras más realistas.

La herramienta está pensada para uso educativo y en entornos controlados. Respeta siempre las políticas y términos de uso de los servicios y la legalidad aplicable.

---

## Requirements

Fichero `requirements.txt` recomendado:

```
requests>=2.25.1
beautifulsoup4>=4.9.3
lxml>=4.6.0
```

- `requests` — para realizar peticiones HTTP.  
- `beautifulsoup4` — para parsear HTML y extraer URLs.  
- `lxml` — parser opcional para acelerar BeautifulSoup (puede usarse el parser por defecto si no se instala).

Instalación (virtualenv recomendado):

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

---

## Usage

Ejecuta el script con `python3 osintscanner_targeted_v2.py` junto con las opciones necesarias.

**Reglas obligatorias:** Debes pasar exactamente una de las siguientes opciones: `-t` (un único target), `-l` (lookup/palabra) o `-T` (fichero de targets). Si omites estas opciones el script mostrará un error y un ejemplo de uso.

**Opciones principales** (resumen):

- `-t`, `--target` : Dominio o subdominio único. La query se ejecuta como `site:<target> <query>`.
- `-l`, `--lookup` : Término/lookup para incluir en la query global (no restringe por `site:`). Útil para combinar un nombre con un dork.
- `-T`, `--targets-file` : Fichero con una lista de targets (uno por línea). Se ejecuta `site:<target> <query>` para cada entrada.
- `-q`, `--query` : Query o dork a ejecutar (puedes usar `{target}` como marcador si quieres substitución explícita).
- `-e`, `--engine` : `google` o `bing`.
- `-p`, `--pages` : Número de páginas a recuperar por query (default: 1).
- `-n`, `--threads` : Número de threads (default: 2).
- `--save` : Nombre de fichero CSV para exportar resultados.
- `--user-agent` : User-Agent por defecto.
- `--rotate-ua` : Activa rotación simple de UAs desde una lista interna.
- `--realistic-headers` : Añade cabeceras HTTP adicionales para hacer las peticiones más parecidas a un navegador.

**Ayuda y ejemplos:** El script incluye ejemplos en su `-h`. También mostrará un ejemplo automático cuando falten las opciones obligatorias.

### Ejemplos concretos

1. Buscar en un dominio concreto:

```bash
python3 osintscanner_targeted_v2.py -t example.com -q "filetype:env DB_PASSWORD" -e google
```
(Ejecuta: `site:example.com filetype:env DB_PASSWORD`)

2. Lookup global (no restringido por site):

```bash
python3 osintscanner_targeted_v2.py -l example.com -q "password" -e bing
```
(Ejecuta: `example.com password` — útil cuando el dork no debe estar limitado por site:)

3. Lista de targets desde fichero y salvar resultados:

```bash
python3 osintscanner_targeted_v2.py -T targets.txt -q "filetype:pdf confidential" -e google --save results.csv
```

Donde `targets.txt` contiene líneas como:
```
example.com
staging.example.net
dev.example.org
```

---

## Tutorial

A continuación un pequeño tutorial paso a paso para un caso de uso típico.

### 1) Preparación

1. Crea un entorno virtual e instala dependencias (ver sección *Requirements*).
2. Coloca `osintscanner_targeted_v2.py` en un directorio de trabajo.
3. (Opcional) Crea `targets.txt` si vas a usar `-T`.

### 2) Escenario A — búsqueda dirigida por dominio

Objetivo: buscar PDFs confidenciales en `example.com`.

Comando:
```
python3 osintscanner_targeted_v2.py -t example.com -q "filetype:pdf confidential" -e google --save example_pdfs.csv
```

Qué ocurre:
- El script forma la query `site:example.com filetype:pdf confidential`.
- Recupera la(s) página(s) de resultados (según `-p`) y extrae URLs.
- Muestra en consola cada URL encontrada y al final guarda `example_pdfs.csv` si se solicitó.

Salida esperada (resumen):
```
[INFO] Searching for 'site:example.com filetype:pdf confidential' on google (1 pages) with 2 threads
[INFO] [+] https://example.com/docs/confidential-report.pdf
[INFO] Found 1 unique URLs
[INFO] Saved results to example_pdfs.csv
```

### 3) Escenario B — búsqueda global combinada (lookup)

Objetivo: buscar menciones de `example.com` junto a `password` en todo el índice (no limitado al sitio).

Comando:
```
python3 osintscanner_targeted_v2.py -l example.com -q "password" -e bing
```

Qué ocurre:
- El script compone la query `example.com password` y la ejecuta.
- Extrae URLs relacionadas y las muestra.

### 4) Escenario C — parallel scan de múltiples targets

Objetivo: para cada target en `targets.txt`, buscar `.env DB_PASSWORD`.

Comando:
```
python3 osintscanner_targeted_v2.py -T targets.txt -q "filetype:env DB_PASSWORD" -e google -p 2 -n 4 --save all_envs.csv
```

Qué ocurre:
- Para cada target del fichero se ejecuta `site:<target> filetype:env DB_PASSWORD`.
- Se usan 4 threads para recuperar páginas (por target) y hasta 2 páginas de resultados por target.
- Los resultados se agregan y se guardan en `all_envs.csv`.

---

## Advanced options

- `--rotate-ua`: selecciona aleatoriamente el User-Agent por petición desde una lista interna. Útil si quieres variar la huella, aunque no garantiza evitar bloqueos.
- `--realistic-headers`: añade cabeceras típicas de navegadores para mejorar la apariencia. Combínalo con delays o rotación.

Ejemplo:
```
python3 osintscanner_targeted_v2.py -t example.com -q "filetype:env DB_PASSWORD" -e google --rotate-ua --realistic-headers
```

---

## Ethics, legal & best practices

- Respeta los términos de servicio de buscadores y sitios web. El scraping de motores de búsqueda puede estar sujeto a restricciones.
- Evita automatizar a alta velocidad: usa `-p` y `-n` con prudencia, añade delays si es necesario y no realices ataques de denegación.
- Para uso repetido o a escala, utiliza APIs oficiales (Google Custom Search API, Bing Web Search API) para cumplir TOS.
- Tratar cualquier dato sensible con responsabilidad y en entornos autorizados.

---

## Troubleshooting

- Si no obtienes resultados: revisa que la query sea válida en el motor elegido; algunos dorks dependen del motor.  
- Si recibes bloqueos o CAPTCHAs: reduce la tasa de peticiones, activa rotación de UA, añade delays o usa APIs oficiales.  
- Errores al guardar CSV: comprueba permisos y rutas.

---

## License

Uso educativo y en entornos controlados. No me hago responsable del uso indebido de la herramienta.

---

Si quieres que genere además un `CHANGELOG.md`, un ejemplo de `targets.txt` o una plantilla de `Makefile` para instalar dependencias y ejecutar pruebas, dímelo y lo creo.