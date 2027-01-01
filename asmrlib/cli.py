"""Typer CLI. Commands:

    asmr fetch QUERY        ad-hoc search or URL (video/channel/playlist)
    asmr fetch-era YEAR     ingest one era year across all config keywords
    asmr classics           full 2012-2016 classics pass
    asmr channels           ingest configured channel back-catalogs
    asmr seeds              ingest configured direct URLs
    asmr index              rebuild the SQLite index from sidecars
    asmr search TEXT        search the library
    asmr stats              counts by year
"""
from __future__ import annotations

from pathlib import Path

import typer
from rich import print as rprint

from . import fetch as fetch_mod
from . import index as index_mod
from .config import load_config

app = typer.Typer(help="Personal ASMR ear cleaning library")


def _library_dir() -> Path:
    d = Path(load_config()["library"]["dir"])
    d.mkdir(parents=True, exist_ok=True)
    return d


@app.command()
def fetch(query: str = typer.Argument(..., help="Keyword, ytsearchN:..., or URL")):
    if not query.startswith(("http", "ytsearch", "ytsearchdate")):
        query = f"ytsearch20:{query}"
    items = fetch_mod.ingest_url(query, _library_dir())
    n = index_mod.rebuild(_library_dir())
    rprint(f"[green]Ingested {len(items)} items. Indexed {n} videos.[/green]")


@app.command("fetch-era")
def fetch_era(year: int = typer.Argument(..., help="Era year, e.g. 2013")):
    cfg = load_config()
    n = fetch_mod.ingest_era(
        year,
        cfg["keywords"],
        cfg["eras"]["classics"]["per_year_results"],
        _library_dir(),
    )
    m = index_mod.rebuild(_library_dir())
    rprint(f"[green]Era {year}: {n} items ingested. Indexed {m} videos.[/green]")


@app.command()
def classics():
    cfg = load_config()
    era = cfg["eras"]["classics"]
    total = 0
    for year in era["years"]:
        total += fetch_mod.ingest_era(
            year, cfg["keywords"], era["per_year_results"], _library_dir()
        )
    m = index_mod.rebuild(_library_dir())
    rprint(f"[green]Classics pass complete: {total} items. Indexed {m} videos.[/green]")


@app.command()
def channels(before: int = typer.Option(None, "--before", help="Only ingest videos uploaded on or before this year")):
    cfg = load_config()
    urls = cfg.get("channels", {}).get("urls", [])
    if not urls:
        rprint("[yellow]No channels configured. Add urls to config/library.toml[/yellow]")
        raise typer.Exit()
    n = fetch_mod.ingest_channels(_library_dir(), urls, date_before=before)
    m = index_mod.rebuild(_library_dir())
    rprint(f"[green]Channels: {n} items. Indexed {m} videos.[/green]")


@app.command()
def seeds():
    cfg = load_config()
    urls = cfg.get("seeds", {}).get("urls", [])
    if not urls:
        rprint("[yellow]No seeds configured. Add urls to config/library.toml[/yellow]")
        raise typer.Exit()
    n = fetch_mod.ingest_seeds(_library_dir(), urls)
    m = index_mod.rebuild(_library_dir())
    rprint(f"[green]Seeds: {n} items. Indexed {m} videos.[/green]")


@app.command()
def index():
    n = index_mod.rebuild(_library_dir())
    rprint(f"[green]Indexed {n} videos.[/green]")


@app.command()
def search(text: str = typer.Argument(...)):
    results = index_mod.search(_library_dir(), text)
    if not results:
        rprint("[yellow]No results. Have you run `asmr index`?[/yellow]")
        raise typer.Exit()
    for r in results:
        rprint(f"[{r['year']}] {r['title']} [dim]— {r['channel']}[/dim]")
        rprint(f"     {r['source_url']}")


@app.command()
def stats():
    s = index_mod.stats(_library_dir())
    rprint(f"Total: [bold]{s['total']}[/bold]")
    for year, count in s["by_year"].items():
        rprint(f"  {year}: {count}")


if __name__ == "__main__":
    app()
