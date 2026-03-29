"""Export report DataFrames to Excel with openpyxl."""

from __future__ import annotations

from pathlib import Path
from typing import Dict

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font
from openpyxl.utils.dataframe import dataframe_to_rows


def export_locations_to_excel(
    location_frames: Dict[str, pd.DataFrame],
    output_path: str | Path,
) -> Path:
    """
    Write one sheet per location. Table includes headers and basic numeric formatting.

    Parameters
    ----------
    location_frames
        Map of location name -> report DataFrame (from calculations.compute_report_dataframe).
    output_path
        Path to .xlsx file.
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    wb = Workbook()
    first = True
    for location, df in location_frames.items():
        if df is None or df.empty:
            continue
        safe_name = _safe_sheet_name(location)
        if first:
            ws = wb.active
            ws.title = safe_name
            first = False
        else:
            ws = wb.create_sheet(title=safe_name)
        _write_sheet(ws, df)

    if first:
        wb.close()
        raise ValueError("No non-empty data to export.")

    wb.save(output_path)
    return output_path


def _safe_sheet_name(name: str, max_len: int = 31) -> str:
    # Excel forbids: \ / * ? : [ ]
    bad = '\\/*?:[]'
    s = "".join("_" if c in bad else c for c in str(name).strip())
    if not s:
        s = "Sheet"
    return s[:max_len]


def _write_sheet(ws, df: pd.DataFrame) -> None:
    header_font = Font(bold=True)
    for col_idx, col_name in enumerate(df.columns, start=1):
        cell = ws.cell(row=1, column=col_idx, value=col_name)
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", wrap_text=True)

    for r_idx, row in enumerate(dataframe_to_rows(df, index=False, header=False), start=2):
        for c_idx, value in enumerate(row, start=1):
            cell = ws.cell(row=r_idx, column=c_idx, value=value)
            # Keep Excel display as General so stored float precision is not visually truncated.
            if isinstance(value, float):
                cell.number_format = "General"
            cell.alignment = Alignment(vertical="top")

    for col_cells in ws.columns:
        max_length = 0
        col_letter = col_cells[0].column_letter
        for cell in col_cells:
            if cell.value is not None:
                max_length = max(max_length, len(str(cell.value)))
        ws.column_dimensions[col_letter].width = min(max_length + 2, 45)
