from __future__ import annotations

import argparse
from pathlib import Path

from kalenderdings.core.calendar_engine import CalendarEngine
from kalenderdings.core.models import CalendarTemplate, CustomEvent, Orientation, PaperFormat
from kalenderdings.core.renderer.pdf_engine import PDFCalendarRenderer
from kalenderdings.core.template_manager import TemplateManager


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="KalenderDings CLI (A4 bis A0)")
    sub = parser.add_subparsers(dest="command", required=True)

    gen = sub.add_parser("generate", help="Jahreskalender als PDF erzeugen")
    gen.add_argument("--year", type=int, default=2027)
    gen.add_argument("--format", dest="paper_format", choices=[f.value for f in PaperFormat], default="A3")
    gen.add_argument("--orientation", choices=[o.value for o in Orientation], default="portrait")
    gen.add_argument("--state", default="SN")
    gen.add_argument("--template", default=None, help="Name einer gespeicherten Vorlage")
    gen.add_argument("--events", default=None, help="Name einer gespeicherten Terminliste")
    gen.add_argument("--out", type=Path, default=Path("output/kalender.pdf"))
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    base_data = Path(__file__).resolve().parent / "data"
    mgr = TemplateManager(base_data)

    if args.command == "generate":
        if args.template:
            tpl = mgr.load_template(args.template)
        else:
            tpl = CalendarTemplate(
                name=f"Kalender {args.year}",
                paper_format=PaperFormat(args.paper_format),
                orientation=Orientation(args.orientation),
                primary_state=args.state,
            )

        events: list[CustomEvent] = []
        event_source = args.events or tpl.events_file
        if event_source:
            events = mgr.load_events(event_source)

        engine = CalendarEngine()
        year_data = engine.build_year(args.year, tpl, custom_events=events)
        renderer = PDFCalendarRenderer()
        renderer.render_year_pdf(args.year, tpl, year_data, args.out)
        print(f"PDF erstellt: {args.out}")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
