import tempfile
import unittest
from pathlib import Path
from datetime import date
from fastapi.testclient import TestClient
import app
from ranking import INITIAL_WEIGHTS, rank, learn, score


class TaskSmartTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.original=app.DB_PATH
        app.DB_PATH=Path(self.temp.name)/"tasks.db"
        self.client=TestClient(app.app)

    def tearDown(self):
        app.DB_PATH=self.original
        self.temp.cleanup()

    def add(self,title,**kw):
        response=self.client.post("/api/tasks",json={"title":title,**kw})
        self.assertEqual(response.status_code,201)
        return response.json()

    def test_lifecycle_and_persistence(self):
        task=self.add("Prepare presentation",priority=3,minutes=45)
        path=f"/api/tasks/{task['id']}"
        self.assertEqual(self.client.get("/api/dashboard").json()["recommended"]["title"],task["title"])
        updated=self.client.put(path,json={"title":"Review slides","minutes":25}).json()
        self.assertEqual(updated["title"],"Review slides")
        self.assertEqual(self.client.patch(path,json={"completed":True}).status_code,200)
        fresh=TestClient(app.app).get("/api/dashboard").json()
        self.assertEqual(fresh["progress"]["percent"],100)
        self.assertIsNone(fresh["recommended"])
        self.client.patch(path,json={"completed":False})
        self.assertEqual(self.client.get("/api/dashboard").json()["progress"]["remaining"],1)
        self.assertEqual(self.client.delete(path).status_code,200)
        self.assertEqual(self.client.delete(path).status_code,404)

    def test_validation(self):
        for payload in [{"title":" "},{"title":"X","minutes":1},{"title":"X","priority":9},{"title":"X","due_date":"bad"}]:
            self.assertEqual(self.client.post("/api/tasks",json=payload).status_code,422)

    def test_feedback_updates(self):
        a=self.add("High priority",priority=3)
        b=self.add("Quick task",priority=1,minutes=5)
        self.assertEqual(self.client.post("/api/feedback",json={"chosen_id":b["id"],"alternative_id":a["id"]}).status_code,200)
        self.assertEqual(self.client.get("/api/dashboard").json()["feedback_count"],1)
        self.assertEqual(self.client.post("/api/feedback",json={"chosen_id":a["id"],"alternative_id":a["id"]}).status_code,400)

    def test_ranking_and_learning(self):
        today=date(2026,1,1)
        a={"id":1,"priority":3,"minutes":120,"due_date":"2026-01-01","completed":0}
        b={"id":2,"priority":1,"minutes":5,"due_date":None,"completed":0}
        self.assertEqual(rank([b,a],today=today)[0]["id"],1)
        updated=learn(INITIAL_WEIGHTS,b,a,today)
        self.assertGreater(score(b,updated,today)-score(a,updated,today),
                           score(b,INITIAL_WEIGHTS,today)-score(a,INITIAL_WEIGHTS,today))
        self.assertEqual(rank([{**a,"completed":1}],today=today),[])

    def test_ui(self):
        self.assertIn("TaskSmart",self.client.get("/").text)
        self.assertEqual(self.client.get("/static/app.js").status_code,200)


if __name__ == "__main__":
    unittest.main()
