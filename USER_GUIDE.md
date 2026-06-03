# User Guide

## Getting Started

### Dashboard Overview

The dashboard shows:
- **Summary Cards**: Total projects, folders, documents, processed percentage
- **Action Required Sections**: 6 categories needing attention
- **Recent Projects Table**: Quick access to your work

### Creating Your First Project

1. Click "Create Project" button on dashboard
2. Enter project name and description
3. Click "Create" - you'll be redirected to project detail page

### Uploading Documents

1. Go to "Upload Management" from dashboard
2. Select your project from dropdown
3. Enter folder name (e.g., "January-Invoices")
4. Choose whether to override old uploads
5. Drag & drop or select PDF files
6. Watch progress bar complete
7. Folder appears in project with document count

### Processing Documents

1. Navigate to "Process Documents" page
2. Select project
3. Choose AI backend:
   - **Claude API**: Best accuracy (requires API key)
   - **Ollama**: Free, private (requires local setup)
4. Click "Start Processing"
5. Monitor real-time progress:
   - Total documents
   - Processed count
   - Needs validation count
   - Failed count

### Validating Results

1. Dashboard shows "Needs Validation" count
2. Click to go to validation page
3. For each document:
   - View PDF on left
   - Edit Markdown on right
   - See confidence scores
   - Click "Approve" or "Reject"
   - Add comments if needed

### Uploading GL Data

1. After all documents validated
2. Go to project detail page
3. Click "Upload GL Data"
4. Select CSV or Excel file
5. System parses and shows entry count

### Running Reconciliation

1. Navigate to "Reconciliation" page
2. Select project
3. Click "Run Reconciliation"
4. Review results:
   - **Matched**: Slip found in GL
   - **Missing**: Slip exists, no GL entry
   - **Mismatch**: Amounts differ
   - **Duplicate**: Same slip matched twice

### Generating Tax Reports

1. After reconciliation complete
2. Go to "Tax Reports" page
3. Select report type:
   - PPN (VAT 11%)
   - PPh 21 (Salary withholding)
   - PPh 23 (Services 2%)
   - SPT (e-Filing format)
4. Choose export format (Excel/CSV)
5. Download report
