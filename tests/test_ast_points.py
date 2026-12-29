import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "update"))
import ast_points as A


def test_only_made_assisted_field_goals_count():
    a = [{"actionType": "2pt", "shotResult": "Made", "assistPersonId": 7}, {"actionType": "3pt", "shotResult": "Made", "assistPersonId": 7},
         {"actionType": "3pt", "shotResult": "Missed", "assistPersonId": 7}, {"actionType": "2pt", "shotResult": "Made"},
         {"actionType": "freethrow", "shotResult": "Made", "assistPersonId": 7}]
    assert A.count(a) == {7: 5}
