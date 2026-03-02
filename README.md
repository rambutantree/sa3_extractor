# Assessment Response Extractor

Extracts student responses from HTML files in a ZIP archive and appends them to a spreadsheet containing reference numbers and marks.

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Run the extractor
python answers_extractor.py assessments.zip

# With custom output path
python answers_extractor.py assessments.zip -o results.csv

# Verbose mode (shows detailed progress)
python answers_extractor.py assessments.zip --verbose
```

## Overview

This tool is designed to process assessment data exported from online assessment systems. It extracts student responses embedded in HTML files and matches them to their corresponding entries in a grading spreadsheet using reference IDs (typically UUIDs).

Use SAXXX marking page to export the answers into zip file


## Features

- ✅ **Smart Excel Reading**: Handles Excel files with corrupt data validation rules by reading raw XML
- ✅ **Automatic Header Detection**: Finds actual data headers even when metadata rows are present
- ✅ **JavaScript Response Extraction**: Parses student responses from `window.markingAnswer` JavaScript objects
- ✅ **UUID & Numeric Matching**: Supports both UUID-based and numeric reference IDs
- ✅ **Clean Text Output**: Removes HTML formatting, scripts, and hidden elements
- ✅ **CSV Export**: Generates a CSV file with all original columns plus extracted responses

## Installation

### Using uv (recommended)

```bash
# Clone or download the project
cd sa3_extractor

# Install dependencies (if needed)
uv sync

# Run the program
uv run python answers_extractor.py <zip_file>
```

### Using pip

```bash
# Install dependencies
pip install -r requirements.txt

# Run the program
python answers_extractor.py <zip_file>
```

### Requirements

- Python 3.8 or higher
- pandas ≥ 2.0.0
- beautifulsoup4 ≥ 4.11.0
- openpyxl ≥ 3.0.0

## Usage

### Command Line Arguments

```bash
python answers_extractor.py <zip_file> [options]
```

**Arguments:**
- `zip_file` - Path to ZIP file containing spreadsheet and HTML response files (required)

**Options:**
- `-o, --output <path>` - Custom output CSV file path (default: `<zip_file>_with_responses.csv`)
- `-v, --verbose` - Enable verbose output (shows each file being processed)
- `--version` - Show program version
- `-h, --help` - Show help message

### Examples

**Basic usage:**
```bash
python answers_extractor.py assessments.zip
```
Output: `assessments_with_responses.csv`

**Custom output path:**
```bash
python answers_extractor.py assessments.zip -o results.csv
```

**Verbose mode (detailed logging):**
```bash
python answers_extractor.py assessments.zip --verbose
```

**With uv:**
```bash
uv run python answers_extractor.py assessments.zip -o results.csv
```

**Show help:**
```bash
python answers_extractor.py --help
```

## Input Format

### ZIP File Structure

The ZIP file must contain:

1. **Spreadsheet** (CSV or Excel format)
   - Must have a column with reference numbers/IDs (e.g., "Reference Number", "Ref")
   - Typically contains student information, marks, and comments

2. **HTML Response Files**
   - HTML files containing student responses embedded in JavaScript
   - Filenames should include reference IDs (e.g., `answer_<UUID>_0.html`)

### Example ZIP Structure

```
MarkingQuestion_AY_2025_Semester_2_C206_Main_FA.zip
├── Marker_MarkingQuestion_Question_24.xlsx          # Grading spreadsheet
└── StudentResponses/
    ├── answer_0007b908-36b7-4521-97ba-5fba63384d03_0.html
    ├── answer_005c9550-2d08-414b-b9db-d07c997143e7_0.html
    ├── answer_0101c4bd-4b80-490e-ae4a-33fa9e0642db_0.html
    └── ...
```

## Output

The program generates a CSV file containing:
- All original columns from the input spreadsheet
- A new **"Response"** column with extracted student answers

### Sample Output

```csv
Reference Number,Score,Response
0007b908-36b7-4521-97ba-5fba63384d03,1.0,"Day 4 and 5 of the sprint backlog are not in used..."
005c9550-2d08-414b-b9db-d07c997143e7,1.0,"Firstly the actual burndown line should be from..."
```

### Console Output

**Normal mode:**
```
Processing: assessments.zip
  Spreadsheet: Marker_MarkingQuestion.xlsx
    -> Loaded 760 rows
  HTML files: 762 found
  Extracting responses...
    -> Extracted 761 responses
  Matched 760/760 responses (100.0%)

Success! Output saved: assessments_with_responses.csv
```

**Verbose mode:**
```
Processing: assessments.zip
  Spreadsheet: Marker_MarkingQuestion.xlsx
    -> Loaded 760 rows
  HTML files: 762 found
Processed: answer_0007b908-36b7-4521-97ba-5fba63384d03_0.html -> Reference: 0007b908-36b7-4521-97ba-5fba63384d03
Processed: answer_005c9550-2d08-414b-b9db-d07c997143e7_0.html -> Reference: 005c9550-2d08-414b-b9db-d07c997143e7
...
  Matched 760/760 responses (100.0%)

Success! Output saved: assessments_with_responses.csv
```

## How It Works

### Processing Pipeline

1. **ZIP Extraction**: Opens and reads the ZIP archive
2. **Spreadsheet Discovery**: Locates CSV/Excel file in the archive
3. **Smart Excel Loading**: 
   - For Excel files: Reads raw XML to bypass data validation errors
   - Automatically detects header row (skips metadata rows)
   - Handles shared strings and cell formatting
4. **HTML Processing**:
   - Finds all HTML files in the archive
   - Extracts `window.markingAnswer` JavaScript object from each file
   - Parses double-encoded JSON to get the actual HTML response
   - Cleans HTML to extract plain text
5. **Reference Matching**:
   - Identifies reference column in spreadsheet
   - Extracts UUIDs or numbers from HTML filenames
   - Matches responses to spreadsheet rows
6. **CSV Export**: Saves combined data to a new CSV file

### Technical Details

#### Excel File Handling

Some assessment systems export Excel files with corrupt data validation rules. The standard pandas `read_excel()` function fails on these files. This tool works around the issue by:

1. Extracting the Excel file (which is actually a ZIP archive)
2. Reading the raw XML from `xl/worksheets/sheet1.xml`
3. Parsing cell values directly from XML
4. Handling shared string references from `xl/sharedStrings.xml`
5. Building a DataFrame from the parsed data

#### Student Response Extraction

Student responses are stored in the HTML files as JavaScript objects:

```javascript
window.markingAnswer = {
    "id": "...",
    "type": 10,
    "response": "\"<span>Student answer here</span>\""
};
```

The `response` field is **double-JSON-encoded** (JSON string containing an HTML string), requiring two parsing steps:

1. Extract the JavaScript object using regex
2. Parse the outer JSON to get the `response` field
3. Parse the inner JSON to get the HTML string
4. Parse the HTML with BeautifulSoup to extract clean text

## Reference Matching

The program automatically:
- Detects the reference column by looking for "reference", "ref", or "number" in column names
- Extracts reference IDs from HTML filenames:
  - **UUID format**: `answer_12345678-1234-1234-1234-123456789abc_0.html` → `12345678-1234-1234-1234-123456789abc`
  - **Numeric format**: `response_12345.html` → `12345`
- Matches using exact string comparison
- Falls back to numeric extraction for partial matches

## Troubleshooting

### "No spreadsheet found in ZIP file"

**Cause**: ZIP doesn't contain a CSV, Excel (.xlsx), or legacy Excel (.xls) file

**Solution**: Verify the ZIP contains a spreadsheet file with one of these extensions

### "Could not identify reference number column"

**Cause**: Spreadsheet doesn't have a column with "reference", "ref", or "number" in the name

**Solution**: Rename the column in your spreadsheet to include one of these keywords

### "Error reading Excel file"

**Cause**: Excel file has issues that prevent even raw XML parsing

**Solution**: Try converting the Excel file to CSV format before adding to the ZIP

### Low match rate (few responses matched)

**Causes**:
- Reference IDs in spreadsheet don't match those in HTML filenames
- HTML files don't contain UUIDs or numbers in their filenames

**Solution**: 
- Check that filenames match the reference column format
- Verify HTML filenames follow the pattern `answer_<reference>_0.html`

### Empty responses extracted

**Causes**:
- HTML files don't contain `window.markingAnswer` JavaScript object
- Students didn't submit responses
- Different HTML structure than expected

**Solution**: 
- Verify the HTML files are from a compatible assessment system
- Check a sample HTML file to see if it contains the JavaScript object

## Project Structure

```
sa3_extractor/
├── answers_extractor.py    # Main extraction script
├── requirements.txt        # Python dependencies
├── README.md              # This file
├── pyproject.toml         # Project metadata (for uv)
└── test-data/             # Test files
```

## Dependencies

- **pandas** (≥2.0.0): Data manipulation and CSV/Excel handling
- **beautifulsoup4** (≥4.11.0): HTML parsing
- **openpyxl** (≥3.0.0): Excel file support (metadata only)

## Technical Notes

- **HTML Parsing**: Uses BeautifulSoup4 with the default html.parser
- **Encoding**: Handles UTF-8 encoded HTML files
- **Hidden Elements**: Removes elements with `display:none` style (e.g., word counters)
- **Whitespace**: Normalizes whitespace in extracted text
- **Output Format**: Always CSV to ensure maximum compatibility
- **Original Data**: Never modifies the original ZIP file or spreadsheet

## Known Limitations

- Only processes the first worksheet in Excel files
- Assumes student responses are in `window.markingAnswer`
- Requires filenames to contain reference IDs
- Output is always CSV format (even if input is Excel)

## License

This project is provided as-is for educational and assessment purposes.
