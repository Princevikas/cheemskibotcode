import ast
from pathlib import Path
from types import SimpleNamespace
import unittest
from typing import Optional, Dict

class OutofList(Exception): pass
class Track:
    def __init__(self, name, requester=None):
        self.name = name
        self.requester = requester
    def __eq__(self, other): return isinstance(other, Track) and self.name == other.name

tree = ast.parse((Path(__file__).resolve().parents[1] / "voicelink/queue.py").read_text())
source_cls = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name=="Queue")
source_cls.body = [node for node in source_cls.body if isinstance(node, ast.FunctionDef) and node.name in ("move","remove","count")]
ns = {"Track":Track,"Optional":Optional,"Dict":Dict,"discord":SimpleNamespace(Member=object),"OutofList":OutofList}
exec(compile(ast.fix_missing_locations(ast.Module(body=[source_cls],type_ignores=[])),"queue-contract","exec"),ns)
def fixture():
    q=ns["Queue"]()
    history,first,second=Track("x","history"),Track("x","a"),Track("x","b")
    q._queue=[history,first,second,Track("z")]
    q._position=1
    q.get_msg=lambda m:m
    return q,history,first,second

class QueueContract(unittest.TestCase):
    def test_remove_duplicate(self):
        q,h,a,b=fixture()
        self.assertIs(q.remove(2)[2], b)
        self.assertIs(q._queue[0],h)
        self.assertIs(q._queue[1],a)
    def test_move_duplicate(self):
        q,h,a,b=fixture()
        self.assertIs(q.move(2,3),b)
        self.assertIs(q._queue[0],h)
        self.assertIs(q._queue[1],a)
        self.assertIs(q._queue[-1],b)
    def test_filter_member(self):
        q,h,a,b=fixture()
        self.assertEqual(list(q.remove(1,3,"b")),[2])
        self.assertIs(q._queue[1],a)
    def test_bounds(self):
        q,h,a,b=fixture()
        with self.assertRaises(OutofList):q.remove(0)
        with self.assertRaises(OutofList):q.move(9,1)
        self.assertIs(q._queue[0],h)
