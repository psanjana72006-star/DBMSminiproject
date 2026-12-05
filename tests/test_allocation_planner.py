import unittest

from routes.allocations import plan_seats


class PlanSeatsTests(unittest.TestCase):
    def setUp(self):
        self.pending = [
            {"registration_id": number, "student_id": number + 100}
            for number in range(1, 8)
        ]
        self.rooms = [
            {
                "room_id": 11,
                "room_number": "Room 101",
                "capacity": 6,
                "highest_seat": 0,
                "used": 0,
            },
            {
                "room_id": 12,
                "room_number": "Room 102",
                "capacity": 4,
                "highest_seat": 0,
                "used": 0,
            },
        ]

    def test_seats_start_at_one_and_continue_in_next_room(self):
        seats = plan_seats(self.pending, self.rooms, 25)

        self.assertEqual([seat[4] for seat in seats], [1, 2, 3, 4, 5, 6, 1])
        self.assertEqual([seat[3] for seat in seats], [11, 11, 11, 11, 11, 11, 12])
        self.assertTrue(all(seat[1] == 25 for seat in seats))

    def test_existing_seats_are_kept_and_new_seats_continue(self):
        room = dict(self.rooms[0], highest_seat=2, used=2)

        seats = plan_seats(self.pending[:2], [room], 30)

        self.assertEqual([seat[4] for seat in seats], [3, 4])

    def test_insufficient_capacity_rejects_all_pending_seats(self):
        with self.assertRaisesRegex(ValueError, "capacity"):
            plan_seats(self.pending[:5], [dict(self.rooms[0], capacity=4)], 25)

    def test_empty_room_list_cannot_accept_students(self):
        with self.assertRaisesRegex(ValueError, "capacity"):
            plan_seats(self.pending[:1], [], 25)


if __name__ == "__main__":
    unittest.main()
