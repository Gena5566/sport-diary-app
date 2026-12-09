from app.services.garmin_service import GarminService

service = GarminService()

if not service.login():
    print("Ошибка авторизации:", service.last_error)
    raise SystemExit(1)

data = service.api.get_heart_rates("2026-11-20")

print("===== HEART RATE DESCRIPTORS =====")

for descriptor in data.get("heartRateValueDescriptors", []):
    print(descriptor)

print("\n===== FIRST 5 HEART RATE VALUES =====")

for item in (data.get("heartRateValues") or [])[:5]:
    print(item)

print("\n===== SUMMARY FIELDS =====")

for key in (
    "restingHeartRate",
    "minHeartRate",
    "maxHeartRate",
    "lastSevenDaysAvgRestingHeartRate",
):
    print(f"{key}: {data.get(key)}")
