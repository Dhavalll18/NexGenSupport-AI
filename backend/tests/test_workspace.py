import tempfile
import os
import unittest
import json
from pathlib import Path
from fastapi.testclient import TestClient
from app.main import create_app
from app.knowledge import KnowledgeStore, fuse_results, valid_citations

class WorkspaceTest(unittest.TestCase):
    def test_demo_isolation_and_stream(self):
        with tempfile.TemporaryDirectory() as tmp:
            store=KnowledgeStore(sqlite_path=str(Path(tmp)/"test.db"))
            app=create_app(store=store,provider=FakeGemini(),password="test-password-123",secret="s"*48)
            with TestClient(app) as c:
                demo=c.post("/api/v1/demo/chat",json={"message":"What is the warranty?"})
                self.assertIn("12 months",demo.json()["data"])
                self.assertEqual(demo.json()["retrieval"],"demo-keyword")
                self.assertEqual(c.get("/api/v1/documents").status_code,401)
                self.assertEqual(c.post("/api/v1/qa/stream",json={"message":"refunds"}).status_code,401)
                login=c.post("/api/v1/login/access-token",data={"username":"admin","password":"test-password-123"})
                h={"Authorization":"Bearer "+login.json()["access_token"]}
                self.assertEqual(c.get("/api/v1/qa/history",headers=h).json()["history"],[])
                self.assertEqual(c.get("/api/v1/documents",headers=h).json()["data"],[])
                self.assertEqual(c.post("/api/v1/documents/upload",headers=h,files={"file":("private.txt",b"Refunds are available within 14 days. Private code: purple-owl.")}).status_code,200)
                demo=c.post("/api/v1/demo/chat",json={"message":"purple owl"})
                self.assertEqual(demo.json()["mode"],"no_match")
                r=c.post("/api/v1/qa/stream",headers=h,json={"message":"refunds available"})
                self.assertEqual(r.status_code,200,r.text)
                events=[json.loads(line) for line in r.text.splitlines()]
                self.assertTrue(any(e["type"]=="delta" for e in events))
                self.assertEqual(events[-1]["type"],"final")
                self.assertEqual(events[-1]["result"]["mode"],"gemini")
                self.assertIn("14 days",events[-1]["result"]["data"])
                self.assertEqual(len(c.get("/api/v1/qa/history",headers=h).json()["history"]),1)
                self.assertEqual(r.headers["cache-control"],"no-store")

    def test_rate_limit(self):
        from app.limits import SlidingLimit
        from fastapi import HTTPException
        cap=SlidingLimit(2)
        cap.check(); cap.check()
        with self.assertRaises(HTTPException) as ctx: cap.check()
        self.assertEqual(ctx.exception.status_code,429)

    def test_hybrid_fusion(self):
        a = {"id":"a","position":0,"name":"a.txt","score":.8,"text":"A"}
        b = {"id":"b","position":0,"name":"b.txt","score":.7,"text":"B"}
        c = {"id":"c","position":1,"name":"c.txt","score":.6,"text":"C"}
        ranked, mode = fuse_results([a,b], [c,b])
        self.assertEqual(mode, "hybrid")
        self.assertEqual(ranked[0]["id"], "b")
        self.assertEqual(len(ranked),3)
        self.assertEqual(fuse_results([a],[])[1],"semantic")

    def test_citation_guard(self):
        self.assertTrue(valid_citations("Policy [1].",1))
        self.assertFalse(valid_citations("Invented answer",1))
        self.assertFalse(valid_citations("Policy [2].",1))
        self.assertFalse(valid_citations("Policy [0].",1))

    def test_workflow(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp)/"test.db")
            store=KnowledgeStore(sqlite_path=path)
            app=create_app(store=store,password="test-password-123",secret="s"*48)
            with TestClient(app) as c:
                self.assertEqual(c.get("/api/v1/documents").status_code,401)
                login=c.post("/api/v1/login/access-token",data={"username":"admin","password":"test-password-123"})
                self.assertEqual(login.status_code,200,login.text)
                h={"Authorization":"Bearer "+login.json()["access_token"]}
                self.assertEqual(c.post("/api/v1/documents/upload",headers=h,files={"file":("bad.txt",b"")}).status_code,413)
                r=c.post("/api/v1/documents/upload",headers=h,files={"file":("policy.txt",b"Refunds are available within 14 days of purchase.")})
                self.assertEqual(r.status_code,200,r.text)
                d=r.json()["id"]
                result=c.post("/api/v1/qa/chat",headers=h,json={"message":"What is the refund policy?"})
                # use an exact term that occurs in the document
                result=c.post("/api/v1/qa/chat",headers=h,json={"message":"How many days are refunds available?"})
                self.assertEqual(result.status_code,200,result.text)
                self.assertIn("14 days",result.json()["data"])
                self.assertEqual(result.json()["citations"][0]["source"],"policy.txt")
                self.assertEqual(len(KnowledgeStore(sqlite_path=path).documents()),1)
                hist=c.get("/api/v1/qa/history",headers=h).json()["history"]
                self.assertEqual(hist[-1]["citations"][0]["source"],"policy.txt")
                self.assertEqual(c.delete("/api/v1/documents/"+d,headers=h).status_code,200)
                self.assertEqual(c.post("/api/v1/qa/chat",headers=h,json={"message":"refunds"}).json()["mode"],"no_match")
                self.assertEqual(c.get("/api/v1/documents",headers=h).json()["data"],[])

class FakeGemini:
    available = True
    embedding_model = "test-vector"
    def embed(self,chunks,query=False):
        return [[1.0,0.0,0.0] for _ in chunks]
    def answer(self,question,sources):
        return "Refunds are available within 14 days. [1]"
    def stream_answer(self,question,sources):
        yield "Refunds are available "
        yield "within 14 days. [1]"

@unittest.skipUnless(os.getenv("TEST_DATABASE_URL"),"Requires a disposable pgvector database")
class PgVectorTest(unittest.TestCase):
    def test_persistent_semantic_pipeline(self):
        store=KnowledgeStore(database_url=os.environ["TEST_DATABASE_URL"])
        app=create_app(store=store,provider=FakeGemini(),password="test-password-123",secret="s"*48)
        with TestClient(app) as c:
            token=c.post("/api/v1/login/access-token",data={"username":"admin","password":"test-password-123"}).json()["access_token"]
            h={"Authorization":"Bearer "+token}
            upload=c.post("/api/v1/documents/upload",headers=h,files={"file":("policy.txt",b"Refunds are available within 14 days.")})
            self.assertEqual(upload.status_code,200,upload.text)
            doc=upload.json()
            try:
                self.assertTrue(doc["embedded"])
                reply=c.post("/api/v1/qa/chat",headers=h,json={"message":"Return policy?"}).json()
                self.assertEqual(reply["mode"],"gemini")
                self.assertEqual(reply["retrieval"],"semantic")
                self.assertTrue(reply["citations"])
                hybrid=c.post("/api/v1/qa/chat",headers=h,json={"message":"refunds available"}).json()
                self.assertEqual(hybrid["retrieval"],"hybrid")
                self.assertEqual(hybrid["mode"],"gemini")
            finally:
                c.delete("/api/v1/documents/"+doc["id"],headers=h)
                c.delete("/api/v1/qa/history",headers=h)

if __name__=="__main__": unittest.main()
