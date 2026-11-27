from src.field_service import Listing, WorkOrderPhoto, choose_follow_up


def test_active_work_precedes_completed_work_and_keeps_photos():
    completed = Listing("a", "Annual check", "Leeds", "completed", "Mina", "Confirm invoice", ())
    dispatched = Listing("b", "Pump replacement", "York", "dispatched", "Ishan", "Upload arrival photo", (WorkOrderPhoto("photo-1", "panel"),))

    result = choose_follow_up([completed, dispatched])

    assert [item.title for item in result] == ["Pump replacement", "Annual check"]
    assert result[0].photos[0].caption == "panel"
    assert result[0].follow_up == "Upload arrival photo"
