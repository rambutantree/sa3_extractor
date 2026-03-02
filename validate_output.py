"""
Validation script to check the quality of extracted responses.

Usage:
    python validate_output.py <output_csv_path>
"""

import sys
import pandas as pd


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
    if 'Response' not in df.columns:
        print("\n❌ ERROR: 'Response' column not found in output")
        print(f"Available columns: {', '.join(df.columns)}")
        return False
    
    # Calculate statistics
    total_rows = len(df)
    responses_present = df['Response'].notna().sum()
    responses_empty = df['Response'].isna().sum()
    success_rate = (responses_present / total_rows * 100) if total_rows > 0 else 0
    
    # Response length statistics
    response_lengths = df[df['Response'].notna()]['Response'].str.len()
    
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
    print("SAMPLE RESPONSES (first 3)")
    print("=" * 80)
    
    samples = df[df['Response'].notna()].head(3)
    
    for idx, (_, row) in enumerate(samples.iterrows(), 1):
        ref_col = next((col for col in df.columns if 'reference' in col.lower()), None)
        ref_value = row[ref_col] if ref_col else "Unknown"
        
        print(f"\nSample {idx}:")
        print(f"  Reference: {str(ref_value)[:50]}...")
        print(f"  Length: {len(row['Response'])} characters")
        print(f"  Preview: {row['Response'][:150]}...")
        print("-" * 80)
    
    # Check for potential issues
    print("\n" + "=" * 80)
    print("QUALITY CHECKS")
    print("=" * 80)
    
    # Very short responses
    very_short = df[df['Response'].notna() & (df['Response'].str.len() < 20)]
    if len(very_short) > 0:
        print(f"\n⚠️  Warning: {len(very_short)} responses are very short (< 20 chars)")
    else:
        print("\n✓ No suspiciously short responses")
    
    # Check success rate
    if success_rate < 90:
        print(f"⚠️  Warning: Success rate is below 90% ({success_rate:.1f}%)")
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
