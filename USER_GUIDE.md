# RDC Fill Rate Dashboard - User Guide

## 🚀 Quick Start

### Option 1: Upload CSV (Works Now!)

1. Click on the **📁 Upload CSV** section
2. Click "Select CSV File" and choose your RDC Fill Rate CSV file:
   - Example: `C:\Users\gsarina\OneDrive - Walmart Inc\Desktop\Fill Rate\Week 7\RDC Fill Rate.csv`
3. (Optional) Select filters:
   - **GHD Type**: BREAKPACK or CONVEYABLE
   - **Miss Reason**: DC OPS, RDC WORKLOAD NOT COMPLETE, or RECEIPT TIMING
   - **Miss Sub Reason**: Specific sub-categories
4. Click **📤 Upload & Analyze**
5. Watch the magic happen! 🎉

### Option 2: Fetch from GDP (Requires Setup)

To enable GDP integration, you need to grab your Sectoken:

#### Getting Your Sectoken:

1. **Open GDP** in your browser: https://gdp.walmart.com/supply-chain-obsl/table-view
2. **Open Developer Tools** (F12)
3. **Go to Network tab**
4. **Select a date range and click any button** (to trigger an API call)
5. **Click on any `api` or `downloadStaticDataFile` request**
6. **Find the "Sectoken" header** in the Request Headers section
7. **Copy the entire Sectoken value** (it's a very long string)
8. **Open your `.env` file** in the dashboard directory
9. **Paste it**: `SECTOKEN=your_copied_token_here`
10. **Restart the server**:
    ```bash
    # Stop: Ctrl+C in the terminal where it's running
    # Or use Task Manager to kill the uvicorn process
    
    # Restart:
    cd rdc-fillrate-dashboard
    .venv\Scripts\uvicorn.exe main:app --reload --port 8000
    ```

#### Using GDP Integration:

1. Once Sectoken is configured, the **🌐 Fetch from GDP** section will be active
2. **Select Start Date** (defaults to Monday of current week)
3. **Select End Date** (defaults to Sunday of current week)
4. **DC Number** (pre-filled with 6070)
5. Click **🚀 Fetch Data**
6. Data will be pulled directly from GDP!

---

## 📊 Dashboard Features

### Summary Statistics

The top section shows key metrics:

- **Total Records**: Number of fill rate records analyzed
- **Total Misses**: Sum of all OBSL misses
- **Unload SLA Drop**: Items not unloaded within 48 hours (DROP deliveries)
- **Unload SLA Live**: Items not unloaded within 4 hours (LIVE deliveries)
- **Putaway SLA Miss**: Items not put away within 8 hours of receiving
- **Avg Gate→Receiving**: Average time from gate in to receiving
- **Avg Putaway Over**: Average hours over the 8-hour putaway SLA
- **RDC Workload Miss**: Count of RDC workload issues with average hours

### Charts

#### Miss Reason Breakdown (Doughnut Chart)
Shows the distribution of miss reasons:
- DC OPS (Frozen Slot, RDC Voids)
- RDC WORKLOAD NOT COMPLETE
- RECEIPT TIMING (Putaway SLA, Unload SLA Drop/Live)

#### GHD Type Distribution (Bar Chart)
Shows breakdown between:
- BREAKPACK
- CONVEYABLE

### Detailed Records Table

Shows up to 100 records with:
- **Review Date**: When the exception was reviewed
- **Item #**: Item number
- **Description**: Item description
- **OBSL Miss**: Number of units missed
- **Miss Reason**: Category of miss
- **GHD Type**: Breakpack or Conveyable (color-coded)
- **Gate→Rcv (hrs)**: Hours from gate in to receiving
- **Rcv→Put (hrs)**: Hours from receiving to putaway
- **SLA Flags**: Red badges showing which SLAs were missed

---

## 🔍 Understanding SLA Metrics

### Unload SLA Drop (48 hours)
- **What**: Time from Gate In Timestamp to Receiving Timestamp
- **Threshold**: Must be ≤ 48 hours for DROP deliveries
- **Miss**: If Gate→Receiving > 48 hours

### Unload SLA Live (4 hours)
- **What**: Time from Gate In Timestamp to Receiving Timestamp
- **Threshold**: Must be ≤ 4 hours for LIVE deliveries
- **Miss**: If Gate→Receiving > 4 hours

### Putaway SLA (8 hours)
- **What**: Time from Receiving Timestamp to Putaway Timestamp
- **Threshold**: Must be ≤ 8 hours
- **Miss**: If Receiving→Putaway > 8 hours
- **Hours Over**: Shows how many hours past the 8-hour deadline

### RDC Workload Not Complete
- **What**: Items still in process at DC
- **Metric**: Average time items have been waiting (Receiving→Putaway)
- **Note**: If Putaway Timestamp is null, item is still waiting

---

## 🎨 Color Coding (Walmart Brand)

- **Blue (#0053e2)**: Primary actions, statistics
- **Spark Yellow (#ffc220)**: Secondary actions, highlights
- **Red (#ea1100)**: Errors, SLA misses, warnings
- **Green (#2a8703)**: Success states, RDC metrics
- **Gray**: Neutral text and backgrounds

---

## 🛠️ Troubleshooting

### Server Won't Start
```bash
# Make sure you're in the right directory
cd C:\Users\gsarina\Documents\puppy_workspace\rdc-fillrate-dashboard

# Activate virtual environment
.venv\Scripts\activate

# Start server
uvicorn main:app --reload --port 8000
```

### Port 8000 Already in Use
```bash
# Use a different port
uvicorn main:app --reload --port 8001
# Then open: http://localhost:8001
```

### CSV Upload Fails
- Make sure the CSV has the correct column names
- Check that timestamps are in format: `MM/DD/YYYY HH:MM`
- Ensure file is not corrupted

### GDP Fetch Fails
- Verify Sectoken is valid (tokens expire!)
- Make sure you're on Walmart VPN/Eagle WiFi
- Check that date range is valid
- Re-copy Sectoken from browser if needed

---

## 📝 Tips & Best Practices

1. **Start with CSV Upload** to test the dashboard before setting up GDP
2. **Sectoken expires** - you may need to refresh it periodically
3. **Use filters** to drill down into specific issues
4. **Weekly view** is recommended for regular reviews
5. **Hover over table cells** to see full item descriptions
6. **Look for patterns** in the charts to identify systemic issues

---

## 🔄 Updating Data

1. **Upload new CSV**: Just select and upload - old data is replaced
2. **Change date range**: Adjust dates and click Fetch Data again
3. **Change filters**: Select new filters and re-submit
4. **Refresh**: Data stays until you upload/fetch new data

---

## 📧 Need Help?

Built by Code Puppy 🐶 - Your friendly AI coding assistant!

For questions or issues:
- Check the server logs in: `C:\Users\gsarina\AppData\Local\Temp\shell_bg_*.log`
- Restart the server
- Re-upload the CSV
- Verify your Sectoken is current

Happy analyzing! 🎉📊
