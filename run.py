from src.field_service import Listing, WorkOrderPhoto, public_result, choose_follow_up


def main() -> None:
    sample = [
        Listing("north-yard", "Boiler inspection", "Leeds", "completed", "Mina", "Confirm invoice", ()),
        Listing("city-works", "Pump replacement", "York", "dispatched", "Ishan", "Upload arrival photo", (WorkOrderPhoto("https://example.test/pump.jpg", "Pump panel"),)),
    ]
    print(public_result(choose_follow_up(sample)))


if __name__ == "__main__":
    main()
