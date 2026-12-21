
"""
Results Export Module.

Exports the collected analysis statistics into
TXT and PDF reports.

Contributor: Olaribigbe Olamiposi
Task 8: Results Export
"""

import logging
import re
import textwrap
from pathlib import Path

from matplotlib.figure import Figure
from matplotlib.backends.backend_pdf import PdfPages


logger = logging.getLogger(__name__)


def prepare_report(stats):
    """Convert the existing statistics dictionary into report lines."""

    if not isinstance(stats, dict) or not stats:
        raise ValueError("No analysis statistics available to export")

    lines = []

    for key, section in stats.items():

        name = str(section.get("name", key))
        heading = name.replace("_", " ").upper()

        lines.append(heading)
        lines.append("-" * min(len(heading), 76))

        content = section.get("content", [])

        if not isinstance(content, list):
            content = [content]

        for item in content:

            wrapped = textwrap.wrap(
                str(item),
                width=76,
                initial_indent="- ",
                subsequent_indent="  "
            )

            lines.extend(wrapped)

        lines.append("")

    return lines


def export_txt(lines, study_area, output_path):
    """Save the analysis statistics as a TXT report."""

    header = [
        "=" * 76,
        "GEOREACH NG",
        "PROXIMITY ANALYSIS REPORT",
        "GeoDev Lab Africa | Pod 5",
        "=" * 76,
        "",
        f"Study Area: {study_area.title()}",
        "",
        "=" * 76,
        "ANALYSIS RESULTS",
        "=" * 76,
        ""
    ]

    footer = [
        "",
        "=" * 76,
        "END OF ANALYSIS REPORT",
        "Generated automatically by GeoReach NG",
        "=" * 76
    ]

    report = "\n".join(header + lines + footer)

    output_path.write_text(
        report,
        encoding="utf-8"
    )

    logger.info("TXT report saved to %s", output_path)

    return output_path


def export_pdf(lines, study_area, output_path):
    """Save the analysis statistics as a formatted PDF report."""

    lines_per_page = 36

    pages = [
        lines[i:i + lines_per_page]
        for i in range(0, len(lines), lines_per_page)
    ]

    with PdfPages(output_path) as pdf:

        for page_number, page_lines in enumerate(pages, start=1):

            fig = Figure(
                figsize=(8.27, 11.69),
                facecolor="white"
            )

            # Report branding.
            fig.text(
                0.08, 0.95,
                "GeoReach NG",
                fontsize=24,
                fontweight="bold",
                color="#183b32"
            )

            fig.text(
                0.08, 0.915,
                "PROXIMITY ANALYSIS REPORT",
                fontsize=13,
                fontweight="bold"
            )

            fig.text(
                0.08, 0.885,
                "GeoDev Lab Africa | Pod 5",
                fontsize=10,
                color="#555555"
            )

            fig.text(
                0.08, 0.85,
                f"Study Area: {study_area.title()}",
                fontsize=11,
                fontweight="bold"
            )

            # Header separator.
            fig.add_artist(
                __import__("matplotlib").lines.Line2D(
                    [0.08, 0.92],
                    [0.83, 0.83],
                    transform=fig.transFigure,
                    color="#183b32",
                    linewidth=1.5
                )
            )

            # Analysis statistics.
            y = 0.80

            for line in page_lines:

                fig.text(
                    0.08,
                    y,
                    line,
                    fontsize=10,
                    fontfamily="monospace",
                    color="#222222",
                    parse_math=False
                )

                y -= 0.019

            # Footer.
            fig.text(
                0.08, 0.045,
                "Generated automatically by GeoReach NG",
                fontsize=8,
                color="#555555"
            )

            fig.text(
                0.92, 0.045,
                f"Page {page_number} of {len(pages)}",
                fontsize=8,
                ha="right",
                color="#555555"
            )

            pdf.savefig(fig)
            fig.clear()

    logger.info("PDF report saved to %s", output_path)

    return output_path


def export_results(
    stats,
    study_area="Study Area",
    output_format="both",
    output_dir="outputs/reports"
):
    """
    Export analysis results from the statistics dictionary.

    Parameters
    ----------
    stats : dict
        Statistics collected during the analysis pipeline.

    study_area : str
        Name of the study area.

    output_format : str
        Supported values: txt, pdf or both.

    output_dir : str
        Directory where reports will be saved.

    Returns
    -------
    dict
        Paths to the generated reports.
    """

    logger.info("Starting results export")

    study_area = str(study_area)
    output_format = output_format.lower().strip()

    if output_format not in {"txt", "pdf", "both"}:

        raise ValueError(
            "Output format must be txt, pdf or both"
        )

    # Prepare statistics.
    lines = prepare_report(stats)

    # Create the output folder.
    output_dir = Path(output_dir)

    output_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    # Create a safe study-area filename.
    safe_name = re.sub(
        r'[<>:"/\\|?*\x00-\x1f]',
        "_",
        study_area
    ).strip(" .")

    if not safe_name:
        safe_name = "Study Area"

    filename = f"{safe_name}_analysis_report"

    generated_files = {}

    # Generate TXT report.
    if output_format in {"txt", "both"}:

        txt_path = output_dir / f"{filename}.txt"

        generated_files["txt"] = export_txt(
            lines,
            study_area,
            txt_path
        )

    # Generate PDF report.
    if output_format in {"pdf", "both"}:

        pdf_path = output_dir / f"{filename}.pdf"

        generated_files["pdf"] = export_pdf(
            lines,
            study_area,
            pdf_path
        )

    logger.info("Results export completed successfully")

    return generated_files
