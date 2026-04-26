"""
Validation script to check the quality of extracted responses.

Usage:
    python validate_output.py <output_csv_path>
"""

import sys
import pandas as pd


RESPONSE_COLUMN = 'Response'
REFERENCE_COLUMN_KEYWORD = 'reference'
MIN_RESPONSE_LENGTH = 20
SUCCESS_RATE_THRESHOLD = 90
SAMPLE_COUNT = 3


def validate_output(csv_path):
    """Validate the extracted responses in the output CSV."""
    try:
        df = pd.read_csv(csv_path)
    except FileNotFoundError:
        print(f"Error: File not found: {csv_path}")
        return False
    except Exception as e:
        print(f"Error reading CSV: {e}")
        return False
    
    print("=" * 80)
    print("EXTRACTION VALIDATION REPORT")
    print("=" * 80)
    
    # Check if Response column exists
    if RESPONSE_COLUMN not in df.columns:
        print(f"\n❌ ERROR: '{RESPONSE_COLUMN}' column not found in output")
        print(f"Available columns: {', '.join(df.columns)}")
        return False
    
    # Calculate statistics
    total_rows = len(df)
    responses_present = df[RESPONSE_COLUMN].notna().sum()
    responses_empty = df[RESPONSE_COLUMN].isna().sum()
    success_rate = (responses_present / total_rows * 100) if total_rows > 0 else 0
    
    # Response length statistics
    response_lengths = df[df[RESPONSE_COLUMN].notna()][RESPONSE_COLUMN].str.len()
    
    print(f"\n✓ Total rows: {total_rows}")
    print(f"✓ Responses extracted: {responses_present}")
    print(f"✓ Empty/missing responses: {responses_empty}")
    print(f"✓ Success rate: {success_rate:.1f}%")
    
    if len(response_lengths) > 0:
        print(f"\nResponse Length Statistics:")
        print(f"  Average: {response_lengths.mean():.0f} characters")
        print(f"  Minimum: {response_lengths.min()} characters")
        print(f"  Maximum: {response_lengths.max()} characters")
        print(f"  Median: {response_lengths.median():.0f} characters")
    
    # Show sample responses
    print("\n" + "=" * 80)
    print(f"SAMPLE RESPONSES (first {SAMPLE_COUNT})")
    print("=" * 80)
    
    samples = df[df[RESPONSE_COLUMN].notna()].head(SAMPLE_COUNT)
    
    for idx, (_, row) in enumerate(samples.iterrows(), 1):
        ref_col = next((col for col in df.columns if REFERENCE_COLUMN_KEYWORD in col.lower()), None)
        ref_value = row[ref_col] if ref_col else "Unknown"
        
        print(f"\nSample {idx}:")
        print(f"  Reference: {str(ref_value)[:50]}...")
        print(f"  Length: {len(row[RESPONSE_COLUMN])} characters")
        print(f"  Preview: {row[RESPONSE_COLUMN][:150]}...")
        print("-" * 80)
    
    # Check for potential issues
    print("\n" + "=" * 80)
    print("QUALITY CHECKS")
    print("=" * 80)
    
    # Very short responses
    very_short = df[df[RESPONSE_COLUMN].notna() & (df[RESPONSE_COLUMN].str.len() < MIN_RESPONSE_LENGTH)]
    if len(very_short) > 0:
        print(f"\n⚠️  Warning: {len(very_short)} responses are very short (< {MIN_RESPONSE_LENGTH} chars)")
    else:
        print("\n✓ No suspiciously short responses")
    
    # Check success rate
    if success_rate < SUCCESS_RATE_THRESHOLD:
        print(f"⚠️  Warning: Success rate is below {SUCCESS_RATE_THRESHOLD}% ({success_rate:.1f}%)")
    else:
        print(f"✓ Good success rate ({success_rate:.1f}%)")
    
    print("\n" + "=" * 80)
    
    return True


def main():
    """Main entry point."""
    if len(sys.argv) < 2:
        print("Usage: python validate_output.py <output_csv_path>")
        print("\nExample:")
        print("  python validate_output.py output_with_responses.csv")
        return 1
    
    csv_path = sys.argv[1]
    success = validate_output(csv_path)
    
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
