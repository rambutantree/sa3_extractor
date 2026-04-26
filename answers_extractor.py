"""
Assessment Response Extractor

Extracts student responses from HTML files in a ZIP archive and appends them
to a spreadsheet containing reference numbers and marks.
"""

import argparse
import json
import os
import re
import sys
import tempfile
import warnings
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Dict, Optional, Tuple

import pandas as pd
from bs4 import BeautifulSoup


# Constants
EXCEL_NAMESPACE = {'ss': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
EXCEL_SHARED_STRINGS_PATH = 'xl/sharedStrings.xml'
EXCEL_SHEET1_PATH = 'xl/worksheets/sheet1.xml'
SPREADSHEET_EXTENSIONS = ['.csv', '.xlsx', '.xls']
HTML_EXTENSION = '.html'
UUID_PATTERN = r'([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})'
HEADER_KEYWORDS = ['reference', 'number']
REFERENCE_COLUMN_KEYWORDS = ['reference', 'ref', 'number']
MARKING_ANSWER_VAR = 'window.markingAnswer'
MARKING_ANSWER_PATTERN = r'window\.markingAnswer\s*=\s*({.*?});'
RESPONSE_FIELD = 'response'
RESPONSE_COLUMN = 'Response'
OUTPUT_SUFFIX = '_with_responses.csv'
VERSION = '1.0.0'

# Global verbosity flag
VERBOSE = False


def _read_shared_strings(xlsx_zip: zipfile.ZipFile) -> list:
    """Read shared strings table from Excel file."""
    shared_strings = []
    try:
        with xlsx_zip.open(EXCEL_SHARED_STRINGS_PATH) as ss_file:
            ss_tree = ET.parse(ss_file)
            ss_root = ss_tree.getroot()
            
            for si in ss_root.findall('ss:si', EXCEL_NAMESPACE):
                t = si.find('ss:t', EXCEL_NAMESPACE)
                if t is not None and t.text:
                    shared_strings.append(t.text)
                else:
                    # Handle rich text
                    texts = si.findall('.//ss:t', EXCEL_NAMESPACE)
                    shared_strings.append(''.join(t.text for t in texts if t.text))
    except KeyError:
        # No shared strings in this workbook
        pass
    
    return shared_strings


def _extract_cell_value(cell, shared_strings: list) -> str:
    """Extract value from a cell element."""
    value_elem = cell.find('ss:v', EXCEL_NAMESPACE)
    if value_elem is not None and value_elem.text:
        # Check if it's a shared string reference
        if cell.get('t') == 's':
            idx = int(value_elem.text)
            return shared_strings[idx] if idx < len(shared_strings) else ''
        return value_elem.text
    return ''


def _find_header_row(rows_data: list) -> int:
    """Find the row index containing column headers."""
    for idx, row in enumerate(rows_data):
        row_text = ' '.join(str(cell) if cell else '' for cell in row).lower()
        if all(keyword in row_text for keyword in HEADER_KEYWORDS):
            return idx
    return 0


def read_excel_from_zip_raw(xlsx_bytes: bytes) -> pd.DataFrame:
    """
    Read Excel file directly from XML to bypass data validation issues.
    
    Some Excel files exported from assessment systems may have corrupt data
    validation rules that prevent normal reading with pandas or openpyxl.
    This function reads the raw XML data to bypass those issues.
    
    Args:
        xlsx_bytes: Raw bytes of the Excel file
        
    Returns:
        DataFrame containing the spreadsheet data
    """
    # Create temp file for the Excel content
    with tempfile.NamedTemporaryFile(delete=False, suffix='.xlsx') as temp_xlsx:
        temp_xlsx.write(xlsx_bytes)
        temp_xlsx_path = temp_xlsx.name
    
    try:
        # xlsx files are zip archives - extract the sheet data directly
        with zipfile.ZipFile(temp_xlsx_path, 'r') as xlsx_zip:
            shared_strings = _read_shared_strings(xlsx_zip)
            
            # Read first worksheet
            with xlsx_zip.open(EXCEL_SHEET1_PATH) as sheet_file:
                sheet_tree = ET.parse(sheet_file)
                sheet_root = sheet_tree.getroot()
                
                # Extract rows
                rows_data = []
                for row in sheet_root.findall('.//ss:row', EXCEL_NAMESPACE):
                    row_data = []
                    for cell in row.findall('ss:c', EXCEL_NAMESPACE):
                        row_data.append(_extract_cell_value(cell, shared_strings))
                    if row_data:
                        rows_data.append(row_data)
                
                # Convert to DataFrame
                if not rows_data:
                    return pd.DataFrame()
                
                # Normalize row lengths
                max_cols = max(len(row) for row in rows_data)
                for row in rows_data:
                    row.extend([''] * (max_cols - len(row)))
                
                # Find and use header row
                header_row_idx = _find_header_row(rows_data)
                headers = rows_data[header_row_idx]
                data_rows = rows_data[header_row_idx + 1:]
                
                return pd.DataFrame(data_rows, columns=headers)
    finally:
        try:
            os.unlink(temp_xlsx_path)
        except Exception:
            pass


def extract_student_response_from_html(html_content: bytes) -> str:
    """
    Extract student response from assessment HTML file.
    
    The HTML files contain JavaScript with a window.markingAnswer object
    that holds the student's response as a JSON-encoded HTML string.
    
    Args:
        html_content: Raw bytes of the HTML file
        
    Returns:
        Clean text of the student's response
    """
    try:
        soup = BeautifulSoup(html_content, 'html.parser')
        
        # Look for the script containing window.markingAnswer
        for script in soup.find_all('script'):
            if not script.string or MARKING_ANSWER_VAR not in script.string:
                continue
                
            # Extract the JSON object from JavaScript
            match = re.search(
                MARKING_ANSWER_PATTERN,
                script.string,
                re.DOTALL
            )
            if not match:
                continue
            
            # Parse the JSON
            data = json.loads(match.group(1))
            
            # The response field is a JSON-encoded string containing HTML
            if RESPONSE_FIELD not in data or not data[RESPONSE_FIELD]:
                continue
            
            # Parse the JSON-encoded response HTML
            response_html = json.loads(data[RESPONSE_FIELD])
            response_soup = BeautifulSoup(response_html, 'html.parser')
            
            # Remove hidden elements (like word count spans)
            for hidden in response_soup.find_all(
                style=re.compile(r'display:\s*none', re.IGNORECASE)
            ):
                hidden.decompose()
            
            # Get clean text and normalize whitespace
            text = response_soup.get_text(separator=' ', strip=True)
            return ' '.join(text.split())
        
        # Fallback: if no markingAnswer found, return empty string
        return ""
        
    except Exception as e:
        warnings.warn(f"Error extracting response: {e}")
        return ""


def extract_reference_from_filename(filename: str) -> str:
    """
    Extract reference ID from HTML filename.
    
    Supports both UUID-based references (common in assessment systems)
    and numeric references.
    
    Args:
        filename: HTML filename (e.g., "answer_UUID_0.html")
        
    Returns:
        Reference ID (UUID or number)
    """
    basename = os.path.basename(filename)
    
    # Try to extract UUID pattern first (e.g., answer_12345678-1234-1234-1234-123456789abc_0.html)
    uuid_match = re.search(UUID_PATTERN, basename, re.IGNORECASE)
    if uuid_match:
        return uuid_match.group(1)
    
    # Try to extract number from filename
    number_match = re.search(r'(\d+)', basename)
    if number_match:
        return number_match.group(1)
    
    # Fallback to filename without extension
    return os.path.splitext(basename)[0]


def find_spreadsheet_in_zip(zip_file: zipfile.ZipFile) -> Optional[str]:
    """Find the first spreadsheet file in the ZIP archive."""
    for filename in zip_file.namelist():
        if any(filename.lower().endswith(ext) for ext in SPREADSHEET_EXTENSIONS):
            return filename
    return None


def find_html_files_in_zip(zip_file: zipfile.ZipFile) -> list:
    """Find all HTML files in the ZIP archive."""
    return [f for f in zip_file.namelist() if f.lower().endswith(HTML_EXTENSION)]


def load_spreadsheet(zip_file: zipfile.ZipFile, spreadsheet_file: str) -> pd.DataFrame:
    """Load spreadsheet from ZIP file."""
    if spreadsheet_file.lower().endswith('.csv'):
        with zip_file.open(spreadsheet_file) as f:
            return pd.read_csv(f)
    else:
        # Use raw XML parsing for Excel to avoid data validation issues
        xlsx_bytes = zip_file.read(spreadsheet_file)
        return read_excel_from_zip_raw(xlsx_bytes)


def extract_all_responses(zip_file: zipfile.ZipFile, html_files: list) -> Dict[str, str]:
    """
    Extract student responses from all HTML files.
    
    Args:
        zip_file: Open ZIP file object
        html_files: List of HTML file paths in the ZIP
        
    Returns:
        Dictionary mapping reference IDs to response text
    """
    responses = {}
    
    for html_file in html_files:
        ref_id = extract_reference_from_filename(html_file)
        
        with zip_file.open(html_file) as f:
            html_content = f.read()
            response_text = extract_student_response_from_html(html_content)
            responses[ref_id] = response_text
        
        if VERBOSE:
            print(f"Processed: {html_file} -> Reference: {ref_id}")
    
    return responses


def find_reference_column(df: pd.DataFrame) -> Optional[str]:
    """Find the column containing reference numbers/IDs."""
    for col in df.columns:
        col_lower = col.lower()
        if any(keyword in col_lower for keyword in REFERENCE_COLUMN_KEYWORDS):
            return col
    return None


def match_responses_to_spreadsheet(df: pd.DataFrame, responses: Dict[str, str]) -> Tuple[pd.DataFrame, int]:
    """
    Match extracted responses to spreadsheet rows.
    
    Args:
        df: DataFrame containing the spreadsheet
        responses: Dictionary of reference ID -> response text
        
    Returns:
        Tuple of (updated DataFrame, number of matches)
    """
    # Add Response column if it doesn't exist
    if RESPONSE_COLUMN not in df.columns:
        df[RESPONSE_COLUMN] = ''
    
    # Find the reference column
    ref_column = find_reference_column(df)
    if not ref_column:
        if VERBOSE:
            print("Warning: Could not identify reference number column")
            print("Available columns:", ', '.join(df.columns))
        return df, 0
    
    if VERBOSE:
        print(f"Using '{ref_column}' as reference column")
    
    # Match responses to rows
    matched = 0
    for idx, row in df.iterrows():
        ref_value = str(row[ref_column])
        
        # Try exact match first
        if ref_value in responses:
            df.at[idx, RESPONSE_COLUMN] = responses[ref_value]
            matched += 1
        else:
            # Try extracting numbers for matching (fallback)
            ref_match = re.search(r'(\d+)', ref_value)
            if ref_match and ref_match.group(1) in responses:
                df.at[idx, RESPONSE_COLUMN] = responses[ref_match.group(1)]
                matched += 1
    
    return df, matched


def process_zip_file(zip_path: str, output_path: Optional[str] = None) -> Optional[pd.DataFrame]:
    """
    Process ZIP file containing spreadsheet and HTML responses.
    
    Args:
        zip_path: Path to the ZIP file
        output_path: Path for output CSV (optional, auto-generated if not provided)
        
    Returns:
        DataFrame with responses, or None if processing failed
    """
    print(f"Processing: {zip_path}")
    
    # Validate input
    if not os.path.exists(zip_path):
        print(f"Error: ZIP file not found: {zip_path}")
        return None
    
    try:
        with zipfile.ZipFile(zip_path, 'r') as zip_file:
            # Find and load spreadsheet
            spreadsheet_file = find_spreadsheet_in_zip(zip_file)
            if not spreadsheet_file:
                print("Error: No spreadsheet found in ZIP file")
                return None
            
            print(f"  Spreadsheet: {spreadsheet_file}")
            df = load_spreadsheet(zip_file, spreadsheet_file)
            print(f"    -> Loaded {len(df)} rows")
            
            # Find and process HTML files
            html_files = find_html_files_in_zip(zip_file)
            print(f"  HTML files: {len(html_files)} found")
            
            if not html_files:
                print("Warning: No HTML files found in ZIP")
                return df
            
            # Extract all responses
            if not VERBOSE:
                print(f"  Extracting responses...")
            
            responses = extract_all_responses(zip_file, html_files)
            
            if not VERBOSE:
                print(f"    -> Extracted {len(responses)} responses")
            
            # Match responses to spreadsheet
            df, matched = match_responses_to_spreadsheet(df, responses)
            print(f"  Matched {matched}/{len(df)} responses ({matched/len(df)*100:.1f}%)")
        
        # Determine output path
        if output_path is None:
            base_name = os.path.splitext(zip_path)[0]
            output_path = f"{base_name}{OUTPUT_SUFFIX}"
        
        # Save to CSV
        df.to_csv(output_path, index=False)
        print(f"\nSuccess! Output saved: {output_path}")
        
        return df
        
    except Exception as e:
        print(f"Error: {e}")
        if VERBOSE:
            import traceback
            traceback.print_exc()
        return None


def parse_arguments():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description='Extract student responses from HTML files and append to spreadsheet',
        epilog='Example: python answers_extractor.py assessments.zip -o results.csv',
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    parser.add_argument(
        'zip_file',
        type=str,
        help='Path to ZIP file containing spreadsheet and HTML response files'
    )
    
    parser.add_argument(
        '-o', '--output',
        type=str,
        default=None,
        help='Output CSV file path (default: <zip_file>_with_responses.csv)'
    )
    
    parser.add_argument(
        '-v', '--verbose',
        action='store_true',
        help='Enable verbose output (show each file being processed)'
    )
    
    parser.add_argument(
        '--version',
        action='version',
        version=f'%(prog)s {VERSION}'
    )
    
    return parser.parse_args()


def main():
    """Main entry point for the assessment response extractor."""
    args = parse_arguments()
    
    # Validate input file exists
    if not os.path.exists(args.zip_file):
        print(f"Error: ZIP file not found: {args.zip_file}", file=sys.stderr)
        return 1
    
    # Set verbosity (could be used to control print statements)
    global VERBOSE
    VERBOSE = args.verbose
    
    # Process the ZIP file
    result = process_zip_file(args.zip_file, args.output)
    
    return 0 if result is not None else 1


if __name__ == "__main__":
    sys.exit(main())