import json, pathlib, subprocess, sys
B = pathlib.Path(sys.argv[1]).resolve() / "node_modules/.bin"; T = pathlib.Path("plant").resolve(); T.mkdir(exist_ok=True)
X = {
 "no-undef": ("naoExiste();", "noUndeclaredVariables"), "no-unused-vars": ("function f(){const a=1;}f();", "noUnusedVariables"),
 "no-unreachable": ("function f(){return 1;f();}f();", "noUnreachable"), "no-dupe-keys": ("module.exports={a:1,a:2};", "noDuplicateObjectKeys"),
 "no-dupe-else-if": ("const a=module.id;if(a){a();}else if(a){a(1);}", "noDuplicateElseIf"), "no-dupe-args": ("function f(a,a){return a;}f();", "noDuplicateParameters"),
 "no-duplicate-case": ("switch(module.id){case 1:break;case 1:break;}", "noDuplicateCase"), "no-func-assign": ("function f(){}f=1;", "noFunctionAssign"),
 "no-self-assign": ("let a=module.id;a=a;", "noSelfAssign"), "no-unsafe-finally": ("function f(){try{f();}finally{return 1;}}f();", "noUnsafeFinally"),
 "no-unsafe-negation": ("const a=module.id;if(!a in module){a();}", "noUnsafeNegation"), "no-cond-assign": ("let a;if(a=module.id){a();}", "noAssignInExpressions"),
 "no-empty": ("if(module.id){}", "noEmptyBlockStatements"), "no-ex-assign": ("try{module.f();}catch(e){e=1;}", "noCatchAssign"),
 "no-const-assign": ("const a=1;a=2;", "noConstAssign"), "no-import-assign": ("import a from 'fs';a=1;", "noImportAssign"), "no-sparse-arrays": ("module.exports=[1,,2];", "noSparseArray"),
 "no-useless-catch": ("try{module.f();}catch(e){throw e;}", "noUselessCatch"), "use-isnan": ("if(module.id===NaN){module.f();}", "useIsNan"),
 "valid-typeof": ("if(typeof module==='strnig'){module.f();}", "useValidTypeof"), "eqeqeq": ("if(module.id==1){module.f();}", "noDoubleEquals"),
 "no-throw-literal": ("throw 'x';", "useThrowOnlyError"), "complexity": ("function f(a){if(a==1)f();if(a==2)f();if(a==3)f();if(a==4)f();if(a==5)f();if(a==6)f();if(a==7)f();if(a==8)f();if(a==9)f();}f();", "noExcessiveCognitiveComplexity"),
 "max-depth": ("function f(a){if(a){if(a.b){if(a.c){if(a.d){f();}}}}}f();", "noExcessiveNestedBlocks"), "max-params": ("function f(a,b,c,d,e){return a+b+c+d+e;}f();", "useMaxParams"),
 "max-lines-per-function": ("function f(){\n" + "f();\n" * 75 + "}f();", "noExcessiveLinesPerFunction"), "no-console": ("console.log(1);", "noConsole"), "no-debugger": ("debugger;", "noDebugger"),
 "no-dupe-class-members": ("class A{a(){}a(){}}new A();", "noDuplicateClassMembers"), "no-self-compare": ("const a=module.id;if(a===a){a();}", "noSelfCompare"), "no-redeclare": ("var a=1;var a=2;", "noRedeclare"),
 "no-unused-labels": ("a:for(;;){break;}", "noUnusedLabels"), "no-loss-of-precision": ("module.exports=9007199254740993;", "noPrecisionLoss"), "no-empty-pattern": ("const {}=module;", "noEmptyPattern"),
 "no-shadow-restricted-names": ("function f(undefined){return undefined;}f();", "noShadowRestrictedNames"), "getter-return": ("module.exports={get a(){}};", "useGetterReturn"),
 "no-setter-return": ("module.exports={set a(v){return v;}};", "noSetterReturn"), "no-constant-binary-expression": ("module.exports=!module.id==null;", "noConstantBinaryExpressions"),
 "no-unsafe-optional-chaining": ("(module?.f)();new (module?.f)();(module?.id).a;", "noUnsafeOptionalChaining"), "no-var": ("var a=1;module.exports=a;", "noVar")}
OP = {"no-unused-vars": [{"args": "none", "caughtErrors": "none"}], "no-cond-assign": ["except-parens"], "eqeqeq": ["always", {"null": "ignore"}], "complexity": [8], "max-depth": [3], "max-params": [4], "max-lines-per-function": [{"max": 69}]}
(T/"biome").mkdir(exist_ok=True)
(T/"biome/biome.json").write_text(json.dumps({"linter": {"rules": {g: "error" for g in ("suspicious", "correctness", "style", "complexity", "nursery", "performance", "security")}}}))
r = lambda c: subprocess.run(list(map(str, c)), cwd=T, capture_output=True, text=True)
print("\n## Erros plantados: quem pega\n| regra | ESLint | oxlint | Biome |\n|---|---|---|---|")
tot = [0, 0, 0]
for i, (n, (cod, bio)) in enumerate(X.items()):
    mod = n == "no-import-assign"; f = T / f"p{i}.{'mjs' if mod else 'cjs'}"; f.write_text(cod + "\n")
    (T/"eslint.config.mjs").write_text("export default [{files:['**/*.cjs'],languageOptions:{sourceType:'commonjs',globals:{module:'readonly',console:'readonly'}}},{files:['**/*.mjs'],languageOptions:{sourceType:'module'}},{rules:{%s:%s}}];" % (json.dumps(n), json.dumps(["error", *OP.get(n, [])])))
    (T/"ox.json").write_text(json.dumps(dict(categories=dict(correctness="off"), env=dict(node=True, commonjs=True), rules={n: ["error", *OP.get(n, [])]})))
    e = r([B/"eslint", "--no-warn-ignored", "-f", "json", f.name]); o = r([B/"oxlint", "-c", T/"ox.json", "-f", "json", f.name]); b = r([B/"biome", "lint", "--config-path", T/"biome", "--reporter=json", "--max-diagnostics=none", f.name])
    ok = [f'"ruleId":"{n}"' in e.stdout, f"({n})" in o.stdout, f"/{bio}" in b.stdout]
    for k, v in enumerate(ok): tot[k] += v
    extra = "" if all(ok) else " <!-- " + " / ".join(((x.stdout + x.stderr)[:160]).replace("\n", " ") for x, v in zip((e, o, b), ok) if not v) + " -->"
    print("| " + n + " | " + " | ".join("sim" if v else "NÃO" for v in ok) + " |" + extra)
print(f"\nTotal de {len(X)}: ESLint {tot[0]}, oxlint {tot[1]}, Biome {tot[2]}")
