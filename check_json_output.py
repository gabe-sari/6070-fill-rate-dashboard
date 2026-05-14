"""Check the output JSON for new fields."""
import json

with open('test_complete.json', 'r') as f:
    data = json.load(f)

print(f"Data structure: {type(data)}")
print(f"Top-level keys: {list(data.keys())[:10]}")

# Get records
if isinstance(data, list):
    records = data
elif 'records' in data:
    records = data['records']
elif 'data' in data:
    records = data['data']
else:
    records = []
    print("Could not find records in data!")

if records:
    print(f"\nTotal records: {len(records)}")
    sample = records[0]
    
    print("\nNEW FIELDS CHECK:")
    print(f"  Shipment JSON present: {bool(sample.get('Shipment JSON'))}")
    print(f"  Receiving JSON present: {bool(sample.get('Receiving JSON'))}")
    print(f"  TUP Snapshot Ts present: {bool(sample.get('Tup Snapshot Ts'))}")
    print(f"  Gate->RCV hours: {sample.get('gate_to_rcv_hours')}")
    print(f"  RCV->PUT hours: {sample.get('rcv_to_put_hours')}")
    print(f"  Gate->TUP hours: {sample.get('gate_to_tup_hours')}")
    print(f"  TUP->RCV hours: {sample.get('tup_to_rcv_hours')}")
    
    print("\nSample Shipment JSON:")
    shipment_json = sample.get('Shipment JSON')
    if shipment_json:
        print(shipment_json[:300])
    else:
        print("  NULL")
    
    print("\nSample TUP Snapshot:")
    print(f"  {sample.get('Tup Snapshot Ts', 'NULL')}")
    
    print("\nSample record keys:")
    print(f"  {list(sample.keys())[:15]}")
