import threading
import unittest
from unittest.mock import Mock
from soberpro.friends import Friend, FriendsService, filtered_friends
from soberpro.roblox import ApiError, Client

JOB = "12345678-0012-3456-7890-123456789abc"


class FriendTests(unittest.TestCase):
    def setUp(self):
        self.api = Mock()
        self.s = FriendsService(self.api)
        self.p = Friend(1, "login", "Example")
        self.visible = {
            "userId": 1,
            "userPresenceType": 2,
            "placeId": 77,
            "gameId": JOB,
            "lastLocation": "Game",
        }
        self.playing = self.s.presence.apply(self.p, self.visible)

    def test_no_arbitrary_post_and_cancelled_lookup(self):
        fetch = Mock()
        api = Client(fetch)
        with self.assertRaises(ApiError):
            api.public_post("https://users.roblox.com/v1/other", {})
        stop = threading.Event()
        stop.set()
        with self.assertRaises(ApiError):
            FriendsService(api).profiles([1], stop=stop)
        fetch.assert_not_called()

    def test_order_and_filters(self):
        rows = [
            Friend(i, "name", str(i), status=state) for i, state in enumerate([None, 0, 1, 2], 2)
        ] + [self.playing]
        self.assertEqual([p.rank for p in filtered_friends(rows)], [0, 1, 2, 3, 4])
        self.assertEqual(filtered_friends(rows, "@LOG"), [self.playing])
        self.assertEqual(filtered_friends(rows, "xamp"), [self.playing])
        self.assertEqual(len(filtered_friends(rows, online=True)), 3)
        self.assertEqual(filtered_friends(rows, joinable=True), [self.playing])
        self.assertEqual(filtered_friends(rows, favourites=[1], mode=1), [self.playing])
        self.assertEqual(filtered_friends(rows, recent=[1], mode=2), [self.playing])

    def test_private_status_and_no_fabricated_joins(self):
        for fields in [
            {"gameId": None},
            {"canJoin": False},
            {"isJoinable": False},
            {"isPrivate": True},
            {"placeId": None},
            {"userPresenceType": 1},
        ]:
            self.assertFalse(self.s.presence.apply(self.p, self.visible | fields).target)

    def test_presence_denied_still_shows_profile(self):
        self.api.public_post.side_effect = [
            {"data": [{"name": "login", "displayName": "Example", "id": 1}]},
            ApiError("HTTP 403"),
        ]
        self.api.request.return_value = {}
        rows, warning = self.s.profiles([1])
        self.assertEqual(rows, [self.p])
        self.assertIn("403", warning)
        self.assertIsNone(rows[0].status)

    def test_confirm_public_and_recheck_presence(self):
        self.api.public_post.return_value = {"userPresences": [self.visible]}
        service = Mock()
        stop = threading.Event()
        game, job = self.s.check(self.playing, service, stop)
        self.assertEqual((game.place, job), (77, JOB))
        service.public_target.assert_called_once_with(77, JOB, stop)
        self.api.public_post.return_value = {"userPresences": []}
        with self.assertRaises(ApiError):
            self.s.check(self.playing, service, stop)

    def test_public_list_validates_and_deduplicates(self):
        self.api.request.return_value = {"data": [{"id": 5}, {"id": 5}, {}, {"id": True}, {"id": 7}]}
        self.assertEqual(self.s.public_ids("78"), [5, 7])
        self.api.request.assert_called_once_with(
            "https://friends.roblox.com/v1/users/78/friends", 60, stop=None
        )
        self.api.request.side_effect = ApiError("HTTP 403")
        with self.assertRaisesRegex(ApiError, "403"):
            self.s.public_ids("78")
        self.api.public_post.assert_not_called()
