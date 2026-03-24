"""Generate static HTML report from analysis JSON."""
import json
import sys
from pathlib import Path
from datetime import datetime


def generate_html_report(json_file: str = "rdc_analysis_results.json"):
    """Generate a static HTML report from analysis JSON."""
    
    # Load the analysis data
    with open(json_file, 'r') as f:
        data = json.load(f)
    
    summary = data['summary']
    records = data['records']
    miss_breakdown = data['miss_reason_breakdown']
    ghd_breakdown = data['ghd_type_breakdown']
    
    # Pre-compute formatted values to avoid f-string formatting conflicts
    avg_gate = f"{summary['avg_gate_to_receiving_hours']:.1f}" if summary['avg_gate_to_receiving_hours'] else 'N/A'
    avg_putaway_over = f"{summary['avg_putaway_sla_hours_over']:.1f}" if summary['avg_putaway_sla_hours_over'] else 'N/A'
    avg_rcv_to_put = f"{summary['avg_receiving_to_putaway_hours']:.1f}" if summary['avg_receiving_to_putaway_hours'] else 'N/A'
    avg_rdc_hrs = f"{summary['avg_rdc_workload_hours_missed']:.1f}" if summary['avg_rdc_workload_hours_missed'] else 'N/A'
    generated_time = datetime.now().strftime('%B %d, %Y at %I:%M %p')
    total_records = summary['total_records']         # row count
    total_misses = summary['total_misses']           # row count (each row = 1 miss exception)
    total_obsl_units = summary.get('total_obsl_miss_units', total_misses)  # sum of OBSL Miss units
    unload_drop = summary['unload_sla_drop_count']
    unload_live = summary['unload_sla_live_count']
    putaway_miss = summary['putaway_sla_miss_count']
    rdc_workload = summary['rdc_workload_count']
    dc_ops = summary['dc_ops_count']
    receipt_timing = summary['receipt_timing_count']
    total_rec_count = len(records)
    
    # Generate HTML
    html = f'''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>RDC Fill Rate Analysis Report - DC 6070 - Week 7</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.js"></script>
    <style>
        @media print {{
            .no-print {{ display: none; }}
            body {{ font-size: 12px; }}
        }}
        .stat-card {{
            transition: all 0.3s ease;
        }}
        .stat-card:hover {{
            transform: translateY(-2px);
            box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
        }}
    </style>
</head>
<body class="bg-gray-50">
    
    <!-- Header -->
    <header class="bg-blue-600 text-white shadow-lg no-print">
        <div class="container mx-auto px-4 py-6">
            <h1 class="text-3xl font-bold">RDC Fill Rate Analysis Report</h1>
            <p class="text-blue-100 mt-2">DC 6070 - Generated {generated_time}</p>
        </div>
    </header>
    
    <main class="container mx-auto px-4 py-8">
        
        <!-- Executive Summary -->
        <div class="bg-white rounded-lg shadow-md p-6 mb-8">
            <h2 class="text-2xl font-bold text-gray-800 mb-6">Executive Summary</h2>
            
            <div class="grid grid-cols-2 md:grid-cols-4 gap-4">
                
                <!-- Row 1: Core miss counts -->
                <div class="stat-card bg-blue-50 border border-blue-200 rounded-lg p-4">
                    <div class="text-blue-600 text-sm font-semibold uppercase">Total Misses</div>
                    <div class="text-3xl font-bold text-gray-800 mt-2">{total_misses:,}</div>
                    <div class="text-xs text-gray-500 mt-1">Exception records</div>
                </div>
                
                <div class="stat-card bg-gray-50 border border-gray-300 rounded-lg p-4">
                    <div class="text-gray-500 text-sm font-semibold uppercase">OBSL Miss Units</div>
                    <div class="text-3xl font-bold text-gray-800 mt-2">{total_obsl_units:,}</div>
                    <div class="text-xs text-gray-500 mt-1">Total units not shipped</div>
                </div>
                
                <div class="stat-card bg-yellow-50 border border-yellow-200 rounded-lg p-4">
                    <div class="text-yellow-600 text-sm font-semibold uppercase">Unload SLA Drop</div>
                    <div class="text-3xl font-bold text-gray-800 mt-2">{unload_drop:,}</div>
                    <div class="text-xs text-gray-500 mt-1">&gt;48 hours</div>
                </div>
                
                <div class="stat-card bg-yellow-50 border border-yellow-200 rounded-lg p-4">
                    <div class="text-yellow-600 text-sm font-semibold uppercase">Unload SLA Live</div>
                    <div class="text-3xl font-bold text-gray-800 mt-2">{unload_live:,}</div>
                    <div class="text-xs text-gray-500 mt-1">&gt;4 hours</div>
                </div>
                
                <div class="stat-card bg-red-50 border border-red-200 rounded-lg p-4">
                    <div class="text-red-600 text-sm font-semibold uppercase">Putaway SLA Miss</div>
                    <div class="text-3xl font-bold text-gray-800 mt-2">{putaway_miss:,}</div>
                    <div class="text-xs text-gray-500 mt-1">&gt;8 hours</div>
                </div>
                
                <div class="stat-card bg-blue-50 border border-blue-200 rounded-lg p-4">
                    <div class="text-blue-600 text-sm font-semibold uppercase">Avg Gate→Receiving</div>
                    <div class="text-3xl font-bold text-gray-800 mt-2">{avg_gate}</div>
                    <div class="text-xs text-gray-500 mt-1">hours</div>
                </div>
                
                <div class="stat-card bg-red-50 border border-red-200 rounded-lg p-4">
                    <div class="text-red-600 text-sm font-semibold uppercase">Avg Putaway Over</div>
                    <div class="text-3xl font-bold text-gray-800 mt-2">{avg_putaway_over}</div>
                    <div class="text-xs text-gray-500 mt-1">hours over 8hr SLA</div>
                </div>
                
                <div class="stat-card bg-green-50 border border-green-200 rounded-lg p-4">
                    <div class="text-green-600 text-sm font-semibold uppercase">RDC Workload</div>
                    <div class="text-3xl font-bold text-gray-800 mt-2">{rdc_workload:,}</div>
                    <div class="text-xs text-gray-500 mt-1">Avg: {avg_rdc_hrs} hrs</div>
                </div>
            </div>
        </div>
        
        <!-- Charts -->
        <div class="grid grid-cols-1 md:grid-cols-2 gap-6 mb-8">
            <div class="bg-white rounded-lg shadow-md p-6">
                <h3 class="text-xl font-bold text-gray-800 mb-4">Miss Reason Breakdown</h3>
                <div style="height: 300px;">
                    <canvas id="miss-reason-chart"></canvas>
                </div>
            </div>
            
            <div class="bg-white rounded-lg shadow-md p-6">
                <h3 class="text-xl font-bold text-gray-800 mb-4">GHD Type Distribution</h3>
                <div style="height: 300px;">
                    <canvas id="ghd-type-chart"></canvas>
                </div>
            </div>
        </div>
        
        <!-- Miss Reason Details -->
        <div class="bg-white rounded-lg shadow-md p-6 mb-8">
            <h3 class="text-xl font-bold text-gray-800 mb-4">Miss Reason Details</h3>
            <table class="min-w-full">
                <thead class="bg-gray-100">
                    <tr>
                        <th class="px-4 py-3 text-left text-sm font-semibold text-gray-700">Reason</th>
                        <th class="px-4 py-3 text-right text-sm font-semibold text-gray-700">Count</th>
                        <th class="px-4 py-3 text-right text-sm font-semibold text-gray-700">Percentage</th>
                    </tr>
                </thead>
                <tbody class="divide-y divide-gray-200">
'''
    
    for item in miss_breakdown:
        html += f'''                    <tr class="hover:bg-gray-50">
                        <td class="px-4 py-3 text-sm text-gray-800">{item['reason']}</td>
                        <td class="px-4 py-3 text-sm text-gray-800 text-right">{item['count']:,}</td>
                        <td class="px-4 py-3 text-sm text-gray-800 text-right">{item['percentage']:.1f}%</td>
                    </tr>
'''
    
    html += '''                </tbody>
            </table>
        </div>
        
        <!-- Sample Records -->
        <div class="bg-white rounded-lg shadow-md p-6 mb-8">
            <h3 class="text-xl font-bold text-gray-800 mb-4">Sample Records (First 100)</h3>
            <div class="overflow-x-auto">
                <table class="min-w-full text-xs">
                    <thead class="bg-gray-100">
                        <tr>
                            <th class="px-2 py-2 text-left text-xs font-semibold text-gray-700">Review Date</th>
                            <th class="px-2 py-2 text-left text-xs font-semibold text-gray-700">Item</th>
                            <th class="px-2 py-2 text-left text-xs font-semibold text-gray-700">Description</th>
                            <th class="px-2 py-2 text-right text-xs font-semibold text-gray-700">Miss</th>
                            <th class="px-2 py-2 text-left text-xs font-semibold text-gray-700">Reason</th>
                            <th class="px-2 py-2 text-left text-xs font-semibold text-gray-700">GHD</th>
                            <th class="px-2 py-2 text-right text-xs font-semibold text-gray-700">Gate→Rcv</th>
                            <th class="px-2 py-2 text-left text-xs font-semibold text-gray-700">SLA Flags</th>
                        </tr>
                    </thead>
                    <tbody class="divide-y divide-gray-200">
'''
    
    for i, record in enumerate(records[:100]):
        sla_flags = []
        if record.get('unload_sla_drop_miss'): sla_flags.append('Drop')
        if record.get('unload_sla_live_miss'): sla_flags.append('Live')
        if record.get('putaway_sla_miss'): sla_flags.append('Put')
        sla_text = ', '.join(sla_flags) if sla_flags else '-'
        
        gate_hrs = record.get('gate_to_receiving_hours')
        gate_text = f"{gate_hrs:.1f}" if gate_hrs else 'N/A'
        
        desc = record.get('item_description', '')[:30] + '...' if len(record.get('item_description', '')) > 30 else record.get('item_description', '')
        
        html += f'''                        <tr class="hover:bg-gray-50">
                            <td class="px-2 py-2 text-xs">{record.get('review_date', '')}</td>
                            <td class="px-2 py-2 text-xs">{record.get('item_number', '')}</td>
                            <td class="px-2 py-2 text-xs" title="{record.get('item_description', '')}">{desc}</td>
                            <td class="px-2 py-2 text-xs text-right">{record.get('obsl_miss', 0)}</td>
                            <td class="px-2 py-2 text-xs">{record.get('miss_reason', 'N/A')[:20]}</td>
                            <td class="px-2 py-2 text-xs"><span class="px-1 py-0.5 bg-blue-100 text-blue-800 rounded text-xs">{record.get('ghd_type', 'N/A')}</span></td>
                            <td class="px-2 py-2 text-xs text-right">{gate_text}</td>
                            <td class="px-2 py-2 text-xs"><span class="text-red-600 font-semibold">{sla_text}</span></td>
                        </tr>
'''
    
    # Chart data
    miss_labels = json.dumps([item['reason'] for item in miss_breakdown])
    miss_data = json.dumps([item['count'] for item in miss_breakdown])
    
    ghd_labels = json.dumps(list(ghd_breakdown.keys()))
    ghd_data = json.dumps(list(ghd_breakdown.values()))
    
    html += f'''                    </tbody>
                </table>
            </div>
            <p class="text-sm text-gray-500 mt-4">Showing 100 of {total_rec_count:,} total records</p>
        </div>
        
    </main>
    
    <footer class="bg-gray-800 text-white py-6 no-print">
        <div class="container mx-auto px-4 text-center">
            <p>RDC Fill Rate Analysis - Generated by Code Puppy</p>
            <p class="text-sm text-gray-400 mt-2">Data Source: {json_file}</p>
        </div>
    </footer>
    
    <script>
        // Miss Reason Chart
        const missCtx = document.getElementById('miss-reason-chart').getContext('2d');
        new Chart(missCtx, {{
            type: 'doughnut',
            data: {{
                labels: {miss_labels},
                datasets: [{{
                    data: {miss_data},
                    backgroundColor: ['#3B82F6', '#FCD34D', '#EF4444', '#10B981', '#9CA3AF']
                }}]
            }},
            options: {{
                responsive: true,
                maintainAspectRatio: false,
                plugins: {{
                    legend: {{
                        position: 'bottom'
                    }}
                }}
            }}
        }});
        
        // GHD Type Chart
        const ghdCtx = document.getElementById('ghd-type-chart').getContext('2d');
        new Chart(ghdCtx, {{
            type: 'bar',
            data: {{
                labels: {ghd_labels},
                datasets: [{{
                    label: 'Count',
                    data: {ghd_data},
                    backgroundColor: '#3B82F6'
                }}]
            }},
            options: {{
                responsive: true,
                maintainAspectRatio: false,
                plugins: {{
                    legend: {{
                        display: false
                    }}
                }},
                scales: {{
                    y: {{
                        beginAtZero: true
                    }}
                }}
            }}
        }});
    </script>
    
</body>
</html>
'''
    
    # Write to file
    output_file = "rdc_fill_rate_report.html"
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write(html)
    
    print(f"\nHTML Report generated: {output_file}")
    print(f"Open this file in your browser to view the interactive report!")
    
    return output_file


if __name__ == "__main__":
    json_file = sys.argv[1] if len(sys.argv) > 1 else "rdc_analysis_results.json"
    generate_html_report(json_file)
