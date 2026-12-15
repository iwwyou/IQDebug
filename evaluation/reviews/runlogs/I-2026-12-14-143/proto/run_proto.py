import os, sys, runpy
proto = os.path.dirname(os.path.abspath(__file__))
script = sys.argv[1]
sys.argv = [script]
src = open(script, encoding="utf-8").read().replace("sys.path.insert(0, os.getcwd())", "sys.path.insert(0, os.getcwd()); sys.path.insert(0, %r)" % proto, 1)
import types
g = {"__name__": "__main__", "__file__": script}
exec(compile(src, script, "exec"), g)
import engine_api; assert os.path.dirname(engine_api.__file__).replace("\\", "/").lower() == proto.replace("\\", "/").lower(), engine_api.__file__
print("[proto engine_api]", engine_api.__file__)
