# Vietnamese Address Extraction using Azure OpenAI

Extract structured address components from Vietnamese addresses using Azure OpenAI's GPT-4 model.

## Setup Instructions

### 1. Create Virtual Environment

```bash
# Create virtual environment
python -m venv venv

# Activate virtual environment
# On Windows:
venv\Scripts\activate

# On macOS/Linux:
source venv/bin/activate
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Environment Variables

Create a `.env` file in the project root with the following variables:

```env
# Azure OpenAI API Configuration (Required)
AZURE_API_KEY=your_azure_openai_api_key
AZURE_ENDPOINT=https://your-endpoint.openai.azure.com
AZURE_API_VERSION=2025-01-01-preview
AZURE_DEPLOYMENT_NAME=your_deployment_name

# Model Configuration
MODEL_NAME=gpt-4.1-mini

# Processing Configuration
MAX_CONCURRENT_REQUESTS=10
ADDRESSES_PER_REQUEST=10
BATCH_SIZE=1000

# File Configuration
DEFAULT_EXCEL_FILE=savills-address.xlsx
DEFAULT_ADDRESS_COLUMN=Full_Address
DEFAULT_OUTPUT_FILE=extracted_addresses.xlsx
```

### Environment Variables Explained

| Variable | Description | Required |
|----------|-------------|----------|
| `AZURE_API_KEY` | Your Azure OpenAI API key | ✅ Yes |
| `AZURE_ENDPOINT` | Azure OpenAI endpoint URL | ✅ Yes |
| `AZURE_API_VERSION` | API version for Azure OpenAI | ✅ Yes |
| `AZURE_DEPLOYMENT_NAME` | Name of your model deployment | ✅ Yes |
| `MODEL_NAME` | GPT model name | No (default: gpt-4.1-mini) |
| `MAX_CONCURRENT_REQUESTS` | Max parallel API calls | No (default: 10) |
| `ADDRESSES_PER_REQUEST` | Addresses per batch | No (default: 10) |
| `BATCH_SIZE` | Processing batch size | No (default: 1000) |
| `DEFAULT_EXCEL_FILE` | Input Excel filename | No (default: savills-address.xlsx) |
| `DEFAULT_ADDRESS_COLUMN` | Address column name | No (default: Full_Address) |
| `DEFAULT_OUTPUT_FILE` | Output filename | No (default: extracted_addresses.xlsx) |

## Usage

### Basic Commands

1. **Test with limited addresses (recommended first run):**
```bash
python main.py --limit 10
```

2. **Process specific Excel file:**
```bash
python main.py --file your_file.xlsx --limit 50
```

3. **Full processing (no limit):**
```bash
python main.py
```

4. **Specify output file:**
```bash
python main.py --output results.xlsx --limit 20
```

### Command Line Options

| Option | Description | Example |
|--------|-------------|---------|
| `--file` | Input Excel file | `--file addresses.xlsx` |
| `--limit` | Limit number of addresses | `--limit 100` |
| `--output` | Output file name | `--output results.xlsx` |
| `--column` | Address column name | `--column Address_Field` |

### Input File Format

Your Excel file should have addresses in a column (default: `Full_Address`):

| Full_Address |
|--------------|
| P.101, Tầng 12, Vincom Center, 25A Nguyen Trai, Phường Ben Nghe, Quận 1 |
| Căn 205, Lầu 5, Landmark 81, 123 Le Loi, Phường Trung Văn, Quận 2 |

### Output Format

The tool extracts these components:
- **unit**: Apartment/unit number (P.101, Căn 205)
- **floor**: Floor number (Tầng 12, 3F)
- **building**: Building name (Vincom Center, Landmark 81)
- **street_number**: Street number (25A, 123)
- **street_name**: Street name (Nguyen Trai, Le Loi)
- **ward_or_district**: Administrative divisions (Phường Ben Nghe, Quận 1)
- **confidence_level**: Extraction confidence (High, Mid, Low)

## Quick Start Example

```bash
# 1. Activate environment
venv\Scripts\activate

# 2. Test with 5 addresses
python main.py --limit 5

# 3. Check output file: extracted_addresses.xlsx
```

For help with commands:
```bash
python main.py --help
```