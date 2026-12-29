"""Print the result for every sample packet with: python show_results.py"""

from packetcheck.store import Store

MARKS = {"pass": "ok      ", "problem": "PROBLEM ", "unclear": "UNCLEAR "}

for packet in Store().all():
    result = packet["result"]
    print(f"{packet['id']} {packet['title']} ({packet['order']['vendor']})")
    print(f"   Suggestion: {result['recommendation'].upper()}   Confidence: {result['confidence']} of 100")
    print(f"   Reason: {result['reason']}")
    for check in result["checks"]:
        print(f"   {MARKS[check['status']]}{check['name']}: {check['detail']}")
    print()
print("A person must review every packet. Nothing was paid.")
