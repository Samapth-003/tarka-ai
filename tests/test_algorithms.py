import unittest
from tarka.algorithms import equation, arithmetic, bayes, logic, optimize, search, number

class SolverTests(unittest.TestCase):
    def test_exact_and_degenerate(self):
        self.assertEqual(equation(dict(a=3,b="0.1",c="1.1"))["x"],"1/3")
        self.assertEqual(equation(dict(a=0,b=3,c=3))["status"],"underdetermined")
        self.assertEqual(equation(dict(a=0,b=3,c=4))["status"],"infeasible")
        for op,expected in [("sum","5"),("product","6"),("ratio","2/3")]:
            self.assertEqual(arithmetic(dict(op=op,values=[2,3]))["value"],expected)
        with self.assertRaises(ValueError):
            arithmetic(dict(op="ratio",values=[1,0]))
        for value in [True,1.2,"1e999","NaN","1/0","9"*500]:
            with self.assertRaises(ValueError):
                number(value)
    def test_posterior(self):
        self.assertEqual(bayes(dict(prior="1/3",likelihood="1/2",alternative="1/4"))["posterior"],"1/2")
        self.assertEqual(bayes(dict(prior=0,likelihood=1,alternative=0))["status"],"unresolved")
        with self.assertRaises(ValueError):
            bayes(dict(prior=3,likelihood=1,alternative=0))
    def test_truth_tables(self):
        for clauses,y in [([["P"],["!P","Q"]],"entailed"),([["!Q"]],"refuted"),
                          ([["P"]],"undetermined"),([["P"],["!P"]],"infeasible")]:
            self.assertEqual(logic(dict(clauses=clauses,query="Q"))["status"],y)
        for q in ["!!Q","Q + R"]:
            with self.assertRaises(ValueError):
                logic(dict(clauses=[],query=q))
    def test_vertices(self):
        d=dict(objective=[2,3],bounds=[[0,3],[0,5]],constraints=[dict(coefficients=[2,2],max=7)])
        self.assertEqual(optimize(d)["objective"],"9")
        self.assertEqual(optimize(dict(d,mode="linear"))["objective"],"21/2")
        self.assertEqual(optimize(dict(d,sense="min"))["objective"],"0")
        self.assertEqual(optimize(dict(d,mode="feasible"))["status"],"feasible")
        for mode in ("linear","integer"):
            self.assertEqual(optimize(dict(d,mode=mode,bounds=[[4,5],[1,3]]))["status"],"infeasible")
        for b in [[[1,0],[1,2]],[[0,10000],[0,1]]]:
            with self.assertRaises(ValueError):
                optimize(dict(d,bounds=b))
    def test_routes(self):
        d=dict(start="x",goal="z",edges=[["x","z",8],["x","y",1],["y","x",1],["y","z",1]])
        self.assertEqual(search(d)["cost"],"2")
        self.assertEqual(search(dict(d,algorithm="bfs"))["cost"],"8")
        for alg in ["dfs","beam","mcts"]:
            result=search(dict(d,algorithm=alg))
            self.assertEqual(result["status"],"feasible")
            self.assertEqual(result["path"][-1],"z")
        self.assertEqual(search(dict(d,edges=[]))["status"],"infeasible")
        self.assertEqual(search(dict(d,limit=1))["status"],"unresolved")
        for bad in [dict(algorithm="eval"),dict(width=40),dict(heuristic={"x":20}),dict(edges=[["x","z",-1]])]:
            with self.assertRaises(ValueError):
                search(dict(d,**bad))

    def test_explicit_plus_sign_matches_pramaan_decimals(self):
        self.assertEqual(number("+5"),5)
        self.assertEqual(number("+0.5"),number("1/2"))
        for bad in ("+","++5","+-5","5+"):
            with self.assertRaises(ValueError):
                number(bad)
