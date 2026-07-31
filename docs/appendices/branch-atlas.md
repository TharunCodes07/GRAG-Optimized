# Runtime Branch Atlas

This appendix is generated from the Python abstract syntax tree by
`python scripts/build_documentation_indexes.py`. It covers explicit `if`/`elif`,
conditional expressions, `try`/`except`, `match`, and `assert` decisions in
`src/`, `scripts/`, and `logger/`. Tests and notebook JSON are intentionally
excluded because this is an atlas of shipped runtime and experiment behavior.

Generated decisions: **707** across **60** files.

How to read an entry:

- **When** is the condition checked by the code.
- **True/success path** is what the branch begins doing when the condition holds.
- **False/failure path** is the explicit `else`, exception handler, or fall-through.
- The action summary shows the first few statements; use the linked file and line
  for the complete implementation.

## `logger/config.py`

Decisions in file: 9.

### 1. Line 15 - if/elif in `module._coerce_level` ([source](../../logger/config.py#L15))

- **When:** `isinstance(level, int)`
- **True/success path:** return level
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Input-shape branch: normalizes more than one supported representation.

### 2. Line 18 - if/elif in `module._coerce_level` ([source](../../logger/config.py#L18))

- **When:** `not hasattr(logging, normalized)`
- **True/success path:** raise ValueError(f"Unknown log level: {level}")
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Validation/fail-fast branch: invalid or incompatible state is rejected explicitly.

### 3. Line 42 - if/elif in `module.setup_logging` ([source](../../logger/config.py#L42))

- **When:** `_CONFIGURED and not force`
- **True/success path:** return logger
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Configuration branch: selects behavior requested by runtime settings.

### 4. Line 45 - if/elif in `module.setup_logging` ([source](../../logger/config.py#L45))

- **When:** `force`
- **True/success path:** iterate with handler
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 5. Line 55 - if/elif in `module.setup_logging` ([source](../../logger/config.py#L55))

- **When:** `enable_console`
- **True/success path:** set console_handler = logging.StreamHandler(); call console_handler.setLevel(_coerce_level(level)); call console_handler.setFormatter(formatter); then 1 more statement(s)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 6. Line 61 - if/elif in `module.setup_logging` ([source](../../logger/config.py#L61))

- **When:** `enable_file`
- **True/success path:** set log_path = Path(log_dir); call log_path.mkdir(parents=True, exist_ok=True); set file_handler = RotatingFileHandler( log_path / filename, maxBytes=max_bytes, backupCount=backup_count, encoding="utf-8", ); then 7 more statement(s)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 7. Line 91 - if/elif in `module.get_logger` ([source](../../logger/config.py#L91))

- **When:** `not _CONFIGURED`
- **True/success path:** call setup_logging()
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Configuration branch: selects behavior requested by runtime settings.

### 8. Line 94 - if/elif in `module.get_logger` ([source](../../logger/config.py#L94))

- **When:** `not name`
- **True/success path:** return logging.getLogger(_ROOT_LOGGER_NAME)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 9. Line 97 - if/elif in `module.get_logger` ([source](../../logger/config.py#L97))

- **When:** `name.startswith(_ROOT_LOGGER_NAME)`
- **True/success path:** return logging.getLogger(name)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

## `scripts/build_capsule_semantic_artifact.py`

Decisions in file: 5.

### 1. Line 35 - conditional expression in `module.main` ([source](../../scripts/build_capsule_semantic_artifact.py#L35))

- **When:** `character.isalnum()`
- **True/success path:** produce character
- **False/failure path:** produce "_"
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 2. Line 43 - if/elif in `module.main` ([source](../../scripts/build_capsule_semantic_artifact.py#L43))

- **When:** `output_path.exists() and not args.refresh`
- **True/success path:** set current = np.load(output_path, allow_pickle=True); set stored = str(current["build_fingerprint"].item()) if "build_fingerprint" in current.files else ""; evaluate a nested if decision
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Availability branch: handles a missing file, artifact, record, or optional dependency.

### 3. Line 45 - conditional expression in `module.main` ([source](../../scripts/build_capsule_semantic_artifact.py#L45))

- **When:** `"build_fingerprint" in current.files`
- **True/success path:** produce str(current["build_fingerprint"].item())
- **False/failure path:** produce ""
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 4. Line 46 - if/elif in `module.main` ([source](../../scripts/build_capsule_semantic_artifact.py#L46))

- **When:** `stored == build_fingerprint`
- **True/success path:** call print(json.dumps({"cache_hit": True, "artifact": str(output_path), "capsules": len(capsule_ids)}, indent=2)); return without a value
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Cache branch: decides whether stored work can be reused or fresh work is required.

### 5. Line 141 - if/elif in `module` ([source](../../scripts/build_capsule_semantic_artifact.py#L141))

- **When:** `__name__ == "__main__"`
- **True/success path:** call main()
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

## `scripts/build_documentation_indexes.py`

Decisions in file: 45.

### 1. Line 27 - conditional expression in `module._one_line` ([source](../../scripts/build_documentation_indexes.py#L27))

- **When:** `len(value) <= limit`
- **True/success path:** produce value
- **False/failure path:** produce value[: limit - 3] + "..."
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 2. Line 32 - if/elif in `module._source` ([source](../../scripts/build_documentation_indexes.py#L32))

- **When:** `value`
- **True/success path:** return _one_line(value)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 3. Line 34 - try/except in `module._source` ([source](../../scripts/build_documentation_indexes.py#L34))

- **When:** `the protected operation completes without a handled exception`
- **True/success path:** return _one_line(ast.unparse(node))
- **False/failure path:** on Exception: return node.__class__.__name__
- **Why it exists:** Failure-handling branch: states the recovery, translation, cleanup, or propagation behavior.

### 4. Line 41 - try/except in `module._target_name` ([source](../../scripts/build_documentation_indexes.py#L41))

- **When:** `the protected operation completes without a handled exception`
- **True/success path:** return _one_line(ast.unparse(node), 100)
- **False/failure path:** on Exception: return node.__class__.__name__
- **Why it exists:** Failure-handling branch: states the recovery, translation, cleanup, or propagation behavior.

### 5. Line 48 - if/elif in `module._statement_summary` ([source](../../scripts/build_documentation_indexes.py#L48))

- **When:** `isinstance(statement, ast.Return)`
- **True/success path:** return "return " + (_source(source, statement.value) if statement.value else "without a value")
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Input-shape branch: normalizes more than one supported representation.

### 6. Line 49 - conditional expression in `module._statement_summary` ([source](../../scripts/build_documentation_indexes.py#L49))

- **When:** `statement.value`
- **True/success path:** produce _source(source, statement.value)
- **False/failure path:** produce "without a value"
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 7. Line 50 - if/elif in `module._statement_summary` ([source](../../scripts/build_documentation_indexes.py#L50))

- **When:** `isinstance(statement, ast.Raise)`
- **True/success path:** return "raise " + (_source(source, statement.exc) if statement.exc else "the active exception")
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Validation/fail-fast branch: invalid or incompatible state is rejected explicitly.

### 8. Line 51 - conditional expression in `module._statement_summary` ([source](../../scripts/build_documentation_indexes.py#L51))

- **When:** `statement.exc`
- **True/success path:** produce _source(source, statement.exc)
- **False/failure path:** produce "the active exception"
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 9. Line 52 - if/elif in `module._statement_summary` ([source](../../scripts/build_documentation_indexes.py#L52))

- **When:** `isinstance(statement, ast.Assign)`
- **True/success path:** set targets = ", ".join(_target_name(value) for value in statement.targets); return f"set {targets} = {_source(source, statement.value)}"
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Input-shape branch: normalizes more than one supported representation.

### 10. Line 55 - if/elif in `module._statement_summary` ([source](../../scripts/build_documentation_indexes.py#L55))

- **When:** `isinstance(statement, ast.AnnAssign)`
- **True/success path:** set value = _source(source, statement.value) if statement.value else "an annotation only"; return f"set {_target_name(statement.target)} = {value}"
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Input-shape branch: normalizes more than one supported representation.

### 11. Line 56 - conditional expression in `module._statement_summary` ([source](../../scripts/build_documentation_indexes.py#L56))

- **When:** `statement.value`
- **True/success path:** produce _source(source, statement.value)
- **False/failure path:** produce "an annotation only"
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 12. Line 58 - if/elif in `module._statement_summary` ([source](../../scripts/build_documentation_indexes.py#L58))

- **When:** `isinstance(statement, ast.AugAssign)`
- **True/success path:** return f"update {_target_name(statement.target)} using {_source(source, statement)}"
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Input-shape branch: normalizes more than one supported representation.

### 13. Line 60 - if/elif in `module._statement_summary` ([source](../../scripts/build_documentation_indexes.py#L60))

- **When:** `isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Call)`
- **True/success path:** return "call " + _source(source, statement.value)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Input-shape branch: normalizes more than one supported representation.

### 14. Line 62 - if/elif in `module._statement_summary` ([source](../../scripts/build_documentation_indexes.py#L62))

- **When:** `isinstance(statement, ast.Break)`
- **True/success path:** return "stop the current loop"
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Input-shape branch: normalizes more than one supported representation.

### 15. Line 64 - if/elif in `module._statement_summary` ([source](../../scripts/build_documentation_indexes.py#L64))

- **When:** `isinstance(statement, ast.Continue)`
- **True/success path:** return "skip to the next loop item"
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Input-shape branch: normalizes more than one supported representation.

### 16. Line 66 - if/elif in `module._statement_summary` ([source](../../scripts/build_documentation_indexes.py#L66))

- **When:** `isinstance(statement, ast.If)`
- **True/success path:** return "evaluate a nested if decision"
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Input-shape branch: normalizes more than one supported representation.

### 17. Line 68 - if/elif in `module._statement_summary` ([source](../../scripts/build_documentation_indexes.py#L68))

- **When:** `isinstance(statement, ast.For)`
- **True/success path:** return "iterate with " + _source(source, statement.target)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Input-shape branch: normalizes more than one supported representation.

### 18. Line 70 - if/elif in `module._statement_summary` ([source](../../scripts/build_documentation_indexes.py#L70))

- **When:** `isinstance(statement, ast.While)`
- **True/success path:** return "repeat while " + _source(source, statement.test)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Input-shape branch: normalizes more than one supported representation.

### 19. Line 72 - if/elif in `module._statement_summary` ([source](../../scripts/build_documentation_indexes.py#L72))

- **When:** `isinstance(statement, ast.With)`
- **True/success path:** return "enter a context-managed operation"
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Input-shape branch: normalizes more than one supported representation.

### 20. Line 74 - if/elif in `module._statement_summary` ([source](../../scripts/build_documentation_indexes.py#L74))

- **When:** `isinstance(statement, ast.Try)`
- **True/success path:** return "enter a protected operation with exception handling"
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Input-shape branch: normalizes more than one supported representation.

### 21. Line 76 - if/elif in `module._statement_summary` ([source](../../scripts/build_documentation_indexes.py#L76))

- **When:** `isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))`
- **True/success path:** return f"define {statement.__class__.__name__.replace('Def', '').lower()} {statement.name}"
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Input-shape branch: normalizes more than one supported representation.

### 22. Line 82 - if/elif in `module._block_summary` ([source](../../scripts/build_documentation_indexes.py#L82))

- **When:** `not statements`
- **True/success path:** return "do nothing"
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 23. Line 85 - if/elif in `module._block_summary` ([source](../../scripts/build_documentation_indexes.py#L85))

- **When:** `len(statements) > 3`
- **True/success path:** call values.append(f"then {len(statements) - 3} more statement(s)")
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 24. Line 92 - if/elif in `module._teaching_note` ([source](../../scripts/build_documentation_indexes.py#L92))

- **When:** `"raise " in text`
- **True/success path:** return "Validation/fail-fast branch: invalid or incompatible state is rejected explicitly."
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Validation/fail-fast branch: invalid or incompatible state is rejected explicitly.

### 25. Line 94 - if/elif in `module._teaching_note` ([source](../../scripts/build_documentation_indexes.py#L94))

- **When:** `"cache" in text or "cached" in text`
- **True/success path:** return "Cache branch: decides whether stored work can be reused or fresh work is required."
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Cache branch: decides whether stored work can be reused or fresh work is required.

### 26. Line 96 - if/elif in `module._teaching_note` ([source](../../scripts/build_documentation_indexes.py#L96))

- **When:** `"exists" in text or "missing" in text or "not found" in text`
- **True/success path:** return "Availability branch: handles a missing file, artifact, record, or optional dependency."
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Availability branch: handles a missing file, artifact, record, or optional dependency.

### 27. Line 98 - if/elif in `module._teaching_note` ([source](../../scripts/build_documentation_indexes.py#L98))

- **When:** `"seed" in text`
- **True/success path:** return "Entity-linking branch: changes behavior according to whether an exact graph seed is available."
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Entity-linking branch: changes behavior according to whether an exact graph seed is available.

### 28. Line 100 - if/elif in `module._teaching_note` ([source](../../scripts/build_documentation_indexes.py#L100))

- **When:** `"capsule" in text`
- **True/success path:** return "Capsule branch: controls construction, selection, compatibility, or fallback behavior."
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

### 29. Line 102 - if/elif in `module._teaching_note` ([source](../../scripts/build_documentation_indexes.py#L102))

- **When:** `"len(" in text or "limit" in text or "max_" in text or "min_" in text`
- **True/success path:** return "Budget/bounds branch: keeps work, memory, or output within a configured limit."
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 30. Line 104 - if/elif in `module._teaching_note` ([source](../../scripts/build_documentation_indexes.py#L104))

- **When:** `"isinstance" in text`
- **True/success path:** return "Input-shape branch: normalizes more than one supported representation."
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Input-shape branch: normalizes more than one supported representation.

### 31. Line 106 - if/elif in `module._teaching_note` ([source](../../scripts/build_documentation_indexes.py#L106))

- **When:** `"config" in text or "enabled" in text or "mode" in text`
- **True/success path:** return "Configuration branch: selects behavior requested by runtime settings."
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Configuration branch: selects behavior requested by runtime settings.

### 32. Line 108 - if/elif in `module._teaching_note` ([source](../../scripts/build_documentation_indexes.py#L108))

- **When:** `"none" in text or "not " in condition.lower() or "empty" in text`
- **True/success path:** return "Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result."
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Availability branch: handles a missing file, artifact, record, or optional dependency.

### 33. Line 139 - conditional expression in `module.ScopeVisitor.visit_If` ([source](../../scripts/build_documentation_indexes.py#L139))

- **When:** `node.orelse`
- **True/success path:** produce _block_summary(node.orelse, self.source)
- **False/failure path:** produce "no explicit else; continue with the statement after this if"
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 34. Line 178 - if/elif in `module.ScopeVisitor.visit_Assert` ([source](../../scripts/build_documentation_indexes.py#L178))

- **When:** `node.msg`
- **True/success path:** update failure using failure += " with " + _source(self.source, node.msg)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 35. Line 197 - conditional expression in `module.ScopeVisitor.visit_Try` ([source](../../scripts/build_documentation_indexes.py#L197))

- **When:** `handler.type`
- **True/success path:** produce _source(self.source, handler.type)
- **False/failure path:** produce "any exception"
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 36. Line 199 - conditional expression in `module.ScopeVisitor.visit_Try` ([source](../../scripts/build_documentation_indexes.py#L199))

- **When:** `handlers`
- **True/success path:** produce "; ".join(handlers)
- **False/failure path:** produce "propagate any exception"
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 37. Line 200 - if/elif in `module.ScopeVisitor.visit_Try` ([source](../../scripts/build_documentation_indexes.py#L200))

- **When:** `node.orelse`
- **True/success path:** update false_action using false_action += "; if no exception: " + _block_summary(node.orelse, self.source)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 38. Line 202 - if/elif in `module.ScopeVisitor.visit_Try` ([source](../../scripts/build_documentation_indexes.py#L202))

- **When:** `node.finalbody`
- **True/success path:** update false_action using false_action += "; always: " + _block_summary(node.finalbody, self.source)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 39. Line 303 - try/except in `module._signature` ([source](../../scripts/build_documentation_indexes.py#L303))

- **When:** `the protected operation completes without a handled exception`
- **True/success path:** return _one_line(ast.unparse(node.args), 220)
- **False/failure path:** on Exception: return "..."
- **Why it exists:** Failure-handling branch: states the recovery, translation, cleanup, or propagation behavior.

### 40. Line 322 - if/elif in `module._render_symbol_index` ([source](../../scripts/build_documentation_indexes.py#L322))

- **When:** `isinstance(node, ast.ClassDef)`
- **True/success path:** call symbols.append( (node.lineno, "class", node.name, ast.get_docstring(node) or "") ); iterate with child
- **False/failure path:** evaluate a nested if decision
- **Why it exists:** Input-shape branch: normalizes more than one supported representation.

### 41. Line 327 - if/elif in `module._render_symbol_index` ([source](../../scripts/build_documentation_indexes.py#L327))

- **When:** `isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef))`
- **True/success path:** call symbols.append( ( child.lineno, "method", f"{node.name}.{child.name}({_signature(child)})", ast.get_docstring(child) or "", ) )
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Input-shape branch: normalizes more than one supported representation.

### 42. Line 336 - if/elif in `module._render_symbol_index` ([source](../../scripts/build_documentation_indexes.py#L336))

- **When:** `isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))`
- **True/success path:** call symbols.append( ( node.lineno, "function", f"{node.name}({_signature(node)})", ast.get_docstring(node) or "", ) )
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Input-shape branch: normalizes more than one supported representation.

### 43. Line 345 - if/elif in `module._render_symbol_index` ([source](../../scripts/build_documentation_indexes.py#L345))

- **When:** `not symbols`
- **True/success path:** skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 44. Line 355 - conditional expression in `module._render_symbol_index` ([source](../../scripts/build_documentation_indexes.py#L355))

- **When:** `docstring`
- **True/success path:** produce docstring.split("\n\n", 1)[0]
- **False/failure path:** produce "No docstring."
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 45. Line 381 - if/elif in `module` ([source](../../scripts/build_documentation_indexes.py#L381))

- **When:** `__name__ == "__main__"`
- **True/success path:** call main()
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

## `scripts/evaluate_query_projection.py`

Decisions in file: 24.

### 1. Line 45 - if/elif in `module.main` ([source](../../scripts/evaluate_query_projection.py#L45))

- **When:** `not manifest_path.exists()`
- **True/success path:** raise FileNotFoundError(f"Missing capsule projection manifest: {manifest_path}")
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Validation/fail-fast branch: invalid or incompatible state is rejected explicitly.

### 2. Line 49 - if/elif in `module.main` ([source](../../scripts/evaluate_query_projection.py#L49))

- **When:** `not expected or expected != actual`
- **True/success path:** raise RuntimeError( "The query projector and capsule embeddings do not describe the same capsule build. " "Retrain the projector against the selected structural artifact." )
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Validation/fail-fast branch: invalid or incompatible state is rejected explicitly.

### 3. Line 64 - conditional expression in `module.main` ([source](../../scripts/evaluate_query_projection.py#L64))

- **When:** `target_manifest`
- **True/success path:** produce projector_dir / target_manifest
- **False/failure path:** produce default_semantic_path
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 4. Line 65 - if/elif in `module.main` ([source](../../scripts/evaluate_query_projection.py#L65))

- **When:** `args.scoring_mode == "raw_semantic" or target_manifest`
- **True/success path:** evaluate a nested if decision; set target_payload = np.load(target_path, allow_pickle=True); set target_ids = [str(value) for value in target_payload["capsule_ids"]]; then 2 more statement(s)
- **False/failure path:** set capsule_embeddings = structural_embeddings
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

### 5. Line 66 - if/elif in `module.main` ([source](../../scripts/evaluate_query_projection.py#L66))

- **When:** `not target_path.exists()`
- **True/success path:** raise FileNotFoundError( f"Missing capsule semantic target artifact: {target_path}. " "Run scripts/build_capsule_semantic_artifact.py first." )
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Validation/fail-fast branch: invalid or incompatible state is rejected explicitly.

### 6. Line 73 - if/elif in `module.main` ([source](../../scripts/evaluate_query_projection.py#L73))

- **When:** `target_ids != capsule_ids`
- **True/success path:** raise RuntimeError("Semantic target capsule IDs do not align with structural capsules.")
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Validation/fail-fast branch: invalid or incompatible state is rejected explicitly.

### 7. Line 90 - if/elif in `module.main` ([source](../../scripts/evaluate_query_projection.py#L90))

- **When:** `path_fields.issubset(payload.files)`
- **True/success path:** set capsule_edge_ids_by_id = { capsule_id: [str(value) for value in edge_ids] for capsule_id, edge_ids in zip(capsule_ids, payload["capsule_edge_ids"]) }; set capsule_node_ids_by_id = { capsule_id: [str(value) for value in node_ids] for capsule_id, node_ids in zip(capsule_ids, payload["capsule_node_ids"]) }; set graph_edges = [ (str(edge_id), str(source), str(target)) for edge_id, source, target in zip( payload["graph_edge_ids"], payload["graph_edge_sources"], payload["graph_edge_targets"], ) ]; then 1 more statement(s)
- **False/failure path:** set (examples, mining_report) = mine_projection_examples( samples, capsule_search_text_by_id, max_examples=args.max_questions, max_positives=None, max_negatives=20, )
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

### 8. Line 125 - if/elif in `module.main` ([source](../../scripts/evaluate_query_projection.py#L125))

- **When:** `not examples`
- **True/success path:** raise RuntimeError("No any-positive projection labels could be mined.")
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Validation/fail-fast branch: invalid or incompatible state is rejected explicitly.

### 9. Line 130 - conditional expression in `module.main` ([source](../../scripts/evaluate_query_projection.py#L130))

- **When:** `args.tag`
- **True/success path:** produce f"_{args.tag}"
- **False/failure path:** produce ""
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 10. Line 137 - conditional expression in `module.main` ([source](../../scripts/evaluate_query_projection.py#L137))

- **When:** `target_path.exists()`
- **True/success path:** produce target_path
- **False/failure path:** produce None
- **Why it exists:** Availability branch: handles a missing file, artifact, record, or optional dependency.

### 11. Line 139 - if/elif in `module.main` ([source](../../scripts/evaluate_query_projection.py#L139))

- **When:** `output_path.exists() and not args.refresh`
- **True/success path:** set cached = _read_json(output_path); evaluate a nested if decision
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Cache branch: decides whether stored work can be reused or fresh work is required.

### 12. Line 141 - if/elif in `module.main` ([source](../../scripts/evaluate_query_projection.py#L141))

- **When:** `cached.get("evaluation_fingerprint") == fingerprint`
- **True/success path:** call print(json.dumps({"cache_hit": True, "report": str(output_path), **cached["metrics"]}, indent=2)); return without a value
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Cache branch: decides whether stored work can be reused or fresh work is required.

### 13. Line 172 - if/elif in `module.main` ([source](../../scripts/evaluate_query_projection.py#L172))

- **When:** `args.scoring_mode == "raw_semantic"`
- **True/success path:** set (ranks, seed_conditioned_ranks) = _raw_semantic_ranks( query_vectors=query_vectors, capsule_embeddings=capsule_embeddings, positive_indices=positive_indices, candidate_indices=seed_candidate_indices, batch_size=args.score_batch_size, )
- **False/failure path:** set encoder = TrainedStructuralEncoder( structural_dir, projector_artifact_dir=projector_dir, ); evaluate a nested if decision; set (ranks, seed_conditioned_ranks) = _best_positive_ranks( encoder=encoder, query_vectors=query_vectors, capsule_embeddings=capsule_embeddings, positive_indices=positive_indices, candidate_indices=seed_candidate_indices, batch_size=args.score_batch_size, device_name=args.de...
- **Why it exists:** Entity-linking branch: changes behavior according to whether an exact graph seed is available.

### 14. Line 185 - if/elif in `module.main` ([source](../../scripts/evaluate_query_projection.py#L185))

- **When:** `encoder.projector is None`
- **True/success path:** raise RuntimeError(f"Could not load query projector from {projector_dir}")
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Validation/fail-fast branch: invalid or incompatible state is rejected explicitly.

### 15. Line 235 - conditional expression in `module.main` ([source](../../scripts/evaluate_query_projection.py#L235))

- **When:** `args.scoring_mode == "raw_semantic"`
- **True/success path:** produce "raw_semantic_cosine"
- **False/failure path:** produce projector_metadata.get("objective", "legacy_single_positive_triplet")
- **Why it exists:** Configuration branch: selects behavior requested by runtime settings.

### 16. Line 239 - conditional expression in `module.main` ([source](../../scripts/evaluate_query_projection.py#L239))

- **When:** `target_path.exists()`
- **True/success path:** produce target_path.name
- **False/failure path:** produce None
- **Why it exists:** Availability branch: handles a missing file, artifact, record, or optional dependency.

### 17. Line 287 - conditional expression in `module._best_positive_ranks` ([source](../../scripts/evaluate_query_projection.py#L287))

- **When:** `device_name == "auto" and torch.cuda.is_available()`
- **True/success path:** produce "cuda"
- **False/failure path:** produce device_name
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 18. Line 289 - if/elif in `module._best_positive_ranks` ([source](../../scripts/evaluate_query_projection.py#L289))

- **When:** `device_name == "auto" and not torch.cuda.is_available()`
- **True/success path:** set device = torch.device("cpu")
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 19. Line 302 - if/elif in `module._best_positive_ranks` ([source](../../scripts/evaluate_query_projection.py#L302))

- **When:** `values.shape[1] < input_dim`
- **True/success path:** set values = np.pad(values, ((0, 0), (0, input_dim - values.shape[1])))
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 20. Line 353 - if/elif in `module._seed_candidate_indices` ([source](../../scripts/evaluate_query_projection.py#L353))

- **When:** `"capsule_node_ids" not in payload.files`
- **True/success path:** return [list(range(len(capsule_ids))) for _ in examples]
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

### 21. Line 363 - conditional expression in `module._seed_candidate_indices` ([source](../../scripts/evaluate_query_projection.py#L363))

- **When:** `match`
- **True/success path:** produce re.sub(r"[^a-zA-Z0-9]+", "_", match.group(1).strip().lower()).strip("_")
- **False/failure path:** produce ""
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 22. Line 386 - if/elif in `module._evaluation_fingerprint` ([source](../../scripts/evaluate_query_projection.py#L386))

- **When:** `target_path is not None`
- **True/success path:** call digest.update(target_path.read_bytes())
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 23. Line 398 - if/elif in `module._read_json` ([source](../../scripts/evaluate_query_projection.py#L398))

- **When:** `not path.exists()`
- **True/success path:** raise FileNotFoundError(path)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Validation/fail-fast branch: invalid or incompatible state is rejected explicitly.

### 24. Line 403 - if/elif in `module` ([source](../../scripts/evaluate_query_projection.py#L403))

- **When:** `__name__ == "__main__"`
- **True/success path:** call main()
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

## `scripts/profile_optimized_latency.py`

Decisions in file: 6.

### 1. Line 53 - conditional expression in `module.main` ([source](../../scripts/profile_optimized_latency.py#L53))

- **When:** `args.candidate_paths is not None`
- **True/success path:** produce args.candidate_paths
- **False/failure path:** produce dataset["optimized_config"].max_candidate_paths
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 2. Line 58 - conditional expression in `module.main` ([source](../../scripts/profile_optimized_latency.py#L58))

- **When:** `args.final_paths is not None`
- **True/success path:** produce args.final_paths
- **False/failure path:** produce dataset["optimized_config"].final_paths_to_llm
- **Why it exists:** Configuration branch: selects behavior requested by runtime settings.

### 3. Line 75 - if/elif in `module.main` ([source](../../scripts/profile_optimized_latency.py#L75))

- **When:** `samples`
- **True/success path:** call pipeline.retrieve(samples[0].question)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 4. Line 134 - conditional expression in `module._summary` ([source](../../scripts/profile_optimized_latency.py#L134))

- **When:** `values`
- **True/success path:** produce statistics.fmean(values)
- **False/failure path:** produce 0.0
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 5. Line 142 - if/elif in `module._percentile` ([source](../../scripts/profile_optimized_latency.py#L142))

- **When:** `not values`
- **True/success path:** return 0.0
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 6. Line 148 - if/elif in `module` ([source](../../scripts/profile_optimized_latency.py#L148))

- **When:** `__name__ == "__main__"`
- **True/success path:** call main()
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

## `scripts/profile_retrieval_latency.py`

Decisions in file: 10.

### 1. Line 44 - if/elif in `module.main` ([source](../../scripts/profile_retrieval_latency.py#L44))

- **When:** `args.embedding_backend == "llama_cpp"`
- **True/success path:** set base_embedding = LlamaCppEmbeddingAdapter( LlamaCppEmbeddingConfig( model=args.embedding_model, base_url=args.llama_cpp_url, timeout_seconds=180.0, batch_size=min(max(args.embedding_batch_size, 16), 256), max_concurrent_requests=args.embedding_request_wo...; set embedding_namespace = local_embedding_cache_namespace(args.embedding_model)
- **False/failure path:** set base_embedding = OllamaEmbeddingAdapter( OllamaEmbeddingConfig( model=args.embedding_model, base_url=args.ollama_url, keep_alive="30m", options=options, timeout_seconds=180.0, batch_size=args.embedding_batch_size, ) ); set embedding_namespace = local_embedding_cache_namespace(args.embedding_model)
- **Why it exists:** Cache branch: decides whether stored work can be reused or fresh work is required.

### 2. Line 76 - if/elif in `module.main` ([source](../../scripts/profile_retrieval_latency.py#L76))

- **When:** `args.candidate_paths is not None or args.final_paths is not None`
- **True/success path:** set optimized = configs["optimized_grag"]; set configs['optimized_grag'] = replace( optimized, max_candidate_paths=( args.candidate_paths if args.candidate_paths is not None else optimized.max_candidate_paths ), final_paths_to_llm=( args.final_paths if args.final_paths is not None else optimized.final_paths_to_...
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 3. Line 81 - conditional expression in `module.main` ([source](../../scripts/profile_retrieval_latency.py#L81))

- **When:** `args.candidate_paths is not None`
- **True/success path:** produce args.candidate_paths
- **False/failure path:** produce optimized.max_candidate_paths
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 4. Line 86 - conditional expression in `module.main` ([source](../../scripts/profile_retrieval_latency.py#L86))

- **When:** `args.final_paths is not None`
- **True/success path:** produce args.final_paths
- **False/failure path:** produce optimized.final_paths_to_llm
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 5. Line 107 - conditional expression in `module.main` ([source](../../scripts/profile_retrieval_latency.py#L107))

- **When:** `args.system == "both"`
- **True/success path:** produce ["normal_grag", "optimized_grag"]
- **False/failure path:** produce [args.system]
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 6. Line 120 - conditional expression in `module.main` ([source](../../scripts/profile_retrieval_latency.py#L120))

- **When:** `system == "normal_grag"`
- **True/success path:** produce vector_index_cache
- **False/failure path:** produce None
- **Why it exists:** Cache branch: decides whether stored work can be reused or fresh work is required.

### 7. Line 126 - if/elif in `module.main` ([source](../../scripts/profile_retrieval_latency.py#L126))

- **When:** `samples`
- **True/success path:** call pipeline.retrieve(samples[0].question)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 8. Line 205 - conditional expression in `module._summary` ([source](../../scripts/profile_retrieval_latency.py#L205))

- **When:** `values`
- **True/success path:** produce statistics.fmean(values)
- **False/failure path:** produce 0.0
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 9. Line 213 - if/elif in `module._percentile` ([source](../../scripts/profile_retrieval_latency.py#L213))

- **When:** `not values`
- **True/success path:** return 0.0
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 10. Line 225 - if/elif in `module` ([source](../../scripts/profile_retrieval_latency.py#L225))

- **When:** `__name__ == "__main__"`
- **True/success path:** call main()
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

## `scripts/repool_rgcn_artifact.py`

Decisions in file: 4.

### 1. Line 40 - if/elif in `module.main` ([source](../../scripts/repool_rgcn_artifact.py#L40))

- **When:** `not metadata_path.exists() or not weights_path.exists()`
- **True/success path:** raise FileNotFoundError(f"Missing R-GCN artifact files under {artifact_dir}")
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Validation/fail-fast branch: invalid or incompatible state is rejected explicitly.

### 2. Line 47 - if/elif in `module.main` ([source](../../scripts/repool_rgcn_artifact.py#L47))

- **When:** `dataset.get("dataset_root")`
- **True/success path:** set adapter_kwargs['root'] = ROOT / str(dataset["dataset_root"])
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 3. Line 77 - conditional expression in `module.main` ([source](../../scripts/repool_rgcn_artifact.py#L77))

- **When:** `torch.cuda.is_available()`
- **True/success path:** produce "cuda"
- **False/failure path:** produce "cpu"
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 4. Line 163 - if/elif in `module` ([source](../../scripts/repool_rgcn_artifact.py#L163))

- **When:** `__name__ == "__main__"`
- **True/success path:** call main()
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

## `scripts/run_grag_evaluation.py`

Decisions in file: 37.

### 1. Line 171 - conditional expression in `module.main` ([source](../../scripts/run_grag_evaluation.py#L171))

- **When:** `args.max_hops is not None`
- **True/success path:** produce args.max_hops
- **False/failure path:** produce dataset.get("retrieval_max_hops", 3)
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 2. Line 176 - if/elif in `module.main` ([source](../../scripts/run_grag_evaluation.py#L176))

- **When:** `args.max_candidate_paths is not None or args.final_paths is not None`
- **True/success path:** set optimized = runtime_configs["optimized_grag"]; set runtime_configs['optimized_grag'] = replace( optimized, max_candidate_paths=( args.max_candidate_paths if args.max_candidate_paths is not None else optimized.max_candidate_paths ), final_paths_to_llm=( args.final_paths if args.final_paths is not None else optimized.final_p...
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 3. Line 181 - conditional expression in `module.main` ([source](../../scripts/run_grag_evaluation.py#L181))

- **When:** `args.max_candidate_paths is not None`
- **True/success path:** produce args.max_candidate_paths
- **False/failure path:** produce optimized.max_candidate_paths
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 4. Line 186 - conditional expression in `module.main` ([source](../../scripts/run_grag_evaluation.py#L186))

- **When:** `args.final_paths is not None`
- **True/success path:** produce args.final_paths
- **False/failure path:** produce optimized.final_paths_to_llm
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 5. Line 191 - if/elif in `module.main` ([source](../../scripts/run_grag_evaluation.py#L191))

- **When:** `args.full_eval and args.max_questions is not None`
- **True/success path:** raise ValueError("Use either --full-eval or --max-questions, not both.")
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Validation/fail-fast branch: invalid or incompatible state is rejected explicitly.

### 6. Line 194 - conditional expression in `module.main` ([source](../../scripts/run_grag_evaluation.py#L194))

- **When:** `args.full_eval`
- **True/success path:** produce None
- **False/failure path:** produce args.max_questions or int(dataset["max_eval_questions"])
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 7. Line 199 - conditional expression in `module.main` ([source](../../scripts/run_grag_evaluation.py#L199))

- **When:** `max_questions is None`
- **True/success path:** produce None
- **False/failure path:** produce max(int(dataset["limit_eval_samples"]), max_questions)
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 8. Line 210 - conditional expression in `module.main` ([source](../../scripts/run_grag_evaluation.py#L210))

- **When:** `max_questions is None`
- **True/success path:** produce bundle.eval_samples
- **False/failure path:** produce bundle.eval_samples[:max_questions]
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 9. Line 216 - if/elif in `module.main` ([source](../../scripts/run_grag_evaluation.py#L216))

- **When:** `args.embedding_backend == "llama_cpp"`
- **True/success path:** set base_embedding = LlamaCppEmbeddingAdapter( LlamaCppEmbeddingConfig( model=embedding_model, base_url=args.llama_cpp_url, timeout_seconds=args.timeout, batch_size=min(max(args.embedding_batch_size, 16), 256), max_concurrent_requests=args.embedding_request_...; set embedding_namespace = local_embedding_cache_namespace(embedding_model)
- **False/failure path:** set base_embedding = OllamaEmbeddingAdapter( OllamaEmbeddingConfig( model=embedding_model, base_url=args.ollama_url, keep_alive="30m", options=ollama_options, timeout_seconds=args.timeout, batch_size=args.embedding_batch_size, ) ); set embedding_namespace = local_embedding_cache_namespace(embedding_model)
- **Why it exists:** Cache branch: decides whether stored work can be reused or fresh work is required.

### 10. Line 266 - conditional expression in `module.main` ([source](../../scripts/run_grag_evaluation.py#L266))

- **When:** `args.system == "both"`
- **True/success path:** produce ["normal_grag", "optimized_grag"]
- **False/failure path:** produce [args.system]
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 11. Line 293 - conditional expression in `module.main` ([source](../../scripts/run_grag_evaluation.py#L293))

- **When:** `system == "optimized_grag"`
- **True/success path:** produce _structural_artifact_fingerprint( str(dataset.get("structural_artifact_name") or dataset["artifact_name"]), str(dataset["artifact_name"]), )
- **False/failure path:** produce None
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 12. Line 305 - conditional expression in `module.main` ([source](../../scripts/run_grag_evaluation.py#L305))

- **When:** `args.run_generation`
- **True/success path:** produce llm_model
- **False/failure path:** produce None
- **Why it exists:** Configuration branch: selects behavior requested by runtime settings.

### 13. Line 319 - if/elif in `module.main` ([source](../../scripts/run_grag_evaluation.py#L319))

- **When:** `needs_execution`
- **True/success path:** evaluate a nested if decision; set pipeline = _build_pipeline( system=system, dataset=dataset, config=config, embedding_adapter=embedding_adapter, llm=llm, vector_index_cache=( normal_vector_index_directory if system == "normal_grag" else None ), ); set started = time.perf_counter(); then 3 more statement(s)
- **False/failure path:** set index_results[system] = { "cache_skipped": True, "seconds": 0.0, "report": None, }
- **Why it exists:** Cache branch: decides whether stored work can be reused or fresh work is required.

### 14. Line 320 - if/elif in `module.main` ([source](../../scripts/run_grag_evaluation.py#L320))

- **When:** `not query_embeddings_precached`
- **True/success path:** call _precache_query_embeddings(embedding_adapter, samples); set query_embeddings_precached = True
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Cache branch: decides whether stored work can be reused or fresh work is required.

### 15. Line 330 - conditional expression in `module.main` ([source](../../scripts/run_grag_evaluation.py#L330))

- **When:** `system == "normal_grag"`
- **True/success path:** produce normal_vector_index_directory
- **False/failure path:** produce None
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 16. Line 350 - if/elif in `module.main` ([source](../../scripts/run_grag_evaluation.py#L350))

- **When:** `pipeline is None`
- **True/success path:** define function execute
- **False/failure path:** evaluate a nested if decision
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 17. Line 353 - if/elif in `module.main` ([source](../../scripts/run_grag_evaluation.py#L353))

- **When:** `args.run_generation`
- **True/success path:** set execute = lambda sample, pipeline=pipeline: pipeline.answer(sample.question)
- **False/failure path:** set execute = lambda sample, pipeline=pipeline: pipeline.retrieve(sample.question)
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 18. Line 508 - if/elif in `module._build_pipeline` ([source](../../scripts/run_grag_evaluation.py#L508))

- **When:** `system == "normal_grag"`
- **True/success path:** return GraphRAG( graph_store=InMemoryGraphStore(), vector_store=NumpyVectorStore(cache_directory=vector_index_cache), embedding_adapter=embedding_adapter, llm=llm, instrumentation=InMemoryComputeTracker(log_stages=False, namespace="normal"), co...
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Cache branch: decides whether stored work can be reused or fresh work is required.

### 19. Line 522 - conditional expression in `module._build_pipeline` ([source](../../scripts/run_grag_evaluation.py#L522))

- **When:** `_has_structural_artifact(structural_dir)`
- **True/success path:** produce TrainedStructuralEncoder( structural_dir, projector_artifact_dir=projector_dir, )
- **False/failure path:** produce None
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 20. Line 546 - if/elif in `module._retrieval_configs` ([source](../../scripts/run_grag_evaluation.py#L546))

- **When:** `max_hops < 1`
- **True/success path:** raise ValueError("--max-hops must be at least 1")
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Validation/fail-fast branch: invalid or incompatible state is rejected explicitly.

### 21. Line 560 - if/elif in `module._index_pipeline` ([source](../../scripts/run_grag_evaluation.py#L560))

- **When:** `bundle.graph_nodes and bundle.graph_edges`
- **True/success path:** set include_documents = bool(dataset.get("normal_index_documents", True)) if isinstance(pipeline, GraphRAG) else not native_only; return pipeline.index_dataset_bundle( bundle, include_documents=include_documents, )
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Input-shape branch: normalizes more than one supported representation.

### 22. Line 562 - conditional expression in `module._index_pipeline` ([source](../../scripts/run_grag_evaluation.py#L562))

- **When:** `isinstance(pipeline, GraphRAG)`
- **True/success path:** produce bool(dataset.get("normal_index_documents", True))
- **False/failure path:** produce not native_only
- **Why it exists:** Input-shape branch: normalizes more than one supported representation.

### 23. Line 575 - if/elif in `module._has_structural_artifact` ([source](../../scripts/run_grag_evaluation.py#L575))

- **When:** `metadata_path.exists()`
- **True/success path:** enter a protected operation with exception handling
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Availability branch: handles a missing file, artifact, record, or optional dependency.

### 24. Line 576 - try/except in `module._has_structural_artifact` ([source](../../scripts/run_grag_evaluation.py#L576))

- **When:** `the protected operation completes without a handled exception`
- **True/success path:** set metadata = json.loads(metadata_path.read_text(encoding="utf-8")); set manifest = str(metadata.get("projection_manifest") or ""); evaluate a nested if decision
- **False/failure path:** on (OSError, json.JSONDecodeError): pass
- **Why it exists:** Failure-handling branch: states the recovery, translation, cleanup, or propagation behavior.

### 25. Line 579 - if/elif in `module._has_structural_artifact` ([source](../../scripts/run_grag_evaluation.py#L579))

- **When:** `manifest and (artifact_dir / manifest.split(":", 1)[0]).exists()`
- **True/success path:** return True
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Availability branch: handles a missing file, artifact, record, or optional dependency.

### 26. Line 587 - try/except in `module._read_json_object` ([source](../../scripts/run_grag_evaluation.py#L587))

- **When:** `the protected operation completes without a handled exception`
- **True/success path:** set value = json.loads(path.read_text(encoding="utf-8"))
- **False/failure path:** on (OSError, json.JSONDecodeError): return {}
- **Why it exists:** Failure-handling branch: states the recovery, translation, cleanup, or propagation behavior.

### 27. Line 591 - conditional expression in `module._read_json_object` ([source](../../scripts/run_grag_evaluation.py#L591))

- **When:** `isinstance(value, dict)`
- **True/success path:** produce value
- **False/failure path:** produce {}
- **Why it exists:** Input-shape branch: normalizes more than one supported representation.

### 28. Line 595 - if/elif in `module._validate_corpus_coverage` ([source](../../scripts/run_grag_evaluation.py#L595))

- **When:** `minimum is None`
- **True/success path:** return without a value
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 29. Line 612 - conditional expression in `module._validate_corpus_coverage` ([source](../../scripts/run_grag_evaluation.py#L612))

- **When:** `measured`
- **True/success path:** produce sum(measured) / len(measured)
- **False/failure path:** produce 1.0
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 30. Line 613 - if/elif in `module._validate_corpus_coverage` ([source](../../scripts/run_grag_evaluation.py#L613))

- **When:** `coverage < float(minimum)`
- **True/success path:** raise RuntimeError( f"Invalid benchmark: corpus answer coverage {coverage:.1%} is below {minimum:.1%}." )
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Validation/fail-fast branch: invalid or incompatible state is rejected explicitly.

### 31. Line 646 - if/elif in `module._structural_artifact_fingerprint` ([source](../../scripts/run_grag_evaluation.py#L646))

- **When:** `metadata_path.exists()`
- **True/success path:** enter a protected operation with exception handling
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Availability branch: handles a missing file, artifact, record, or optional dependency.

### 32. Line 647 - try/except in `module._structural_artifact_fingerprint` ([source](../../scripts/run_grag_evaluation.py#L647))

- **When:** `the protected operation completes without a handled exception`
- **True/success path:** set metadata = json.loads(metadata_path.read_text(encoding="utf-8")); set manifest = str(metadata.get("projection_manifest") or ""); evaluate a nested if decision
- **False/failure path:** on (OSError, json.JSONDecodeError): pass
- **Why it exists:** Failure-handling branch: states the recovery, translation, cleanup, or propagation behavior.

### 33. Line 650 - if/elif in `module._structural_artifact_fingerprint` ([source](../../scripts/run_grag_evaluation.py#L650))

- **When:** `manifest`
- **True/success path:** set manifest_path = structural_directory / manifest.split(":", 1)[0]
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 34. Line 661 - if/elif in `module._structural_artifact_fingerprint` ([source](../../scripts/run_grag_evaluation.py#L661))

- **When:** `not existing`
- **True/success path:** return None
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 35. Line 687 - if/elif in `module._jsonable_report` ([source](../../scripts/run_grag_evaluation.py#L687))

- **When:** `report is None`
- **True/success path:** return None
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 36. Line 697 - conditional expression in `module._dataset_config_json` ([source](../../scripts/run_grag_evaluation.py#L697))

- **When:** `hasattr(value, "__dataclass_fields__")`
- **True/success path:** produce asdict(value)
- **False/failure path:** produce value
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 37. Line 702 - if/elif in `module` ([source](../../scripts/run_grag_evaluation.py#L702))

- **When:** `__name__ == "__main__"`
- **True/success path:** call main()
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

## `src/adapters/datasets/base.py`

Decisions in file: 2.

### 1. Line 35 - if/elif in `module.DatasetBundle.seed_graph_store` ([source](../../src/adapters/datasets/base.py#L35))

- **When:** `self.graph_nodes`
- **True/success path:** call graph_store.upsert_nodes(self.graph_nodes)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 2. Line 37 - if/elif in `module.DatasetBundle.seed_graph_store` ([source](../../src/adapters/datasets/base.py#L37))

- **When:** `self.graph_edges`
- **True/success path:** call graph_store.upsert_edges(self.graph_edges)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

## `src/adapters/datasets/hf_disk.py`

Decisions in file: 4.

### 1. Line 8 - try/except in `module.load_dataset_split` ([source](../../src/adapters/datasets/hf_disk.py#L8))

- **When:** `the protected operation completes without a handled exception`
- **True/success path:** from datasets import DatasetDict, load_from_disk
- **False/failure path:** on ImportError: raise ImportError( "Hugging Face dataset adapters require the 'datasets' package. " "Install it with: pip install datasets" )
- **Why it exists:** Failure-handling branch: states the recovery, translation, cleanup, or propagation behavior.

### 2. Line 17 - if/elif in `module.load_dataset_split` ([source](../../src/adapters/datasets/hf_disk.py#L17))

- **When:** `isinstance(dataset, DatasetDict)`
- **True/success path:** evaluate a nested if decision; return dataset[split]
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Input-shape branch: normalizes more than one supported representation.

### 3. Line 18 - if/elif in `module.load_dataset_split` ([source](../../src/adapters/datasets/hf_disk.py#L18))

- **When:** `split not in dataset`
- **True/success path:** raise KeyError(f"Split '{split}' not found in dataset at {path}")
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Validation/fail-fast branch: invalid or incompatible state is rejected explicitly.

### 4. Line 21 - if/elif in `module.load_dataset_split` ([source](../../src/adapters/datasets/hf_disk.py#L21))

- **When:** `split not in {"", "train"}`
- **True/success path:** raise KeyError(f"Dataset at {path} has no split map; requested split '{split}'")
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Validation/fail-fast branch: invalid or incompatible state is rejected explicitly.

## `src/adapters/datasets/metaqa.py`

Decisions in file: 13.

### 1. Line 44 - conditional expression in `module.MetaQADatasetAdapter.load` ([source](../../src/adapters/datasets/metaqa.py#L44))

- **When:** `qtype_path`
- **True/success path:** produce _read_optional_lines(qtype_path)
- **False/failure path:** produce []
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 2. Line 51 - if/elif in `module.MetaQADatasetAdapter.load` ([source](../../src/adapters/datasets/metaqa.py#L51))

- **When:** `qa_path is None`
- **True/success path:** raise FileNotFoundError( "Could not find MetaQA QA file for " f"hop={self.config.hop}, variant={self.config.variant}, split={self.config.split}" )
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Validation/fail-fast branch: invalid or incompatible state is rejected explicitly.

### 3. Line 97 - if/elif in `module.MetaQADatasetAdapter.load` ([source](../../src/adapters/datasets/metaqa.py#L97))

- **When:** `"\t" not in line`
- **True/success path:** skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 4. Line 110 - conditional expression in `module.MetaQADatasetAdapter.load` ([source](../../src/adapters/datasets/metaqa.py#L110))

- **When:** `index < len(qtypes)`
- **True/success path:** produce qtypes[index]
- **False/failure path:** produce None
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 5. Line 141 - if/elif in `module._resolve_metaqa_kb_root` ([source](../../src/adapters/datasets/metaqa.py#L141))

- **When:** `(root / "kb.txt").exists()`
- **True/success path:** return root
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Availability branch: handles a missing file, artifact, record, or optional dependency.

### 6. Line 144 - if/elif in `module._resolve_metaqa_kb_root` ([source](../../src/adapters/datasets/metaqa.py#L144))

- **When:** `not matches`
- **True/success path:** raise FileNotFoundError(f"Could not find MetaQA kb.txt under {root}")
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Validation/fail-fast branch: invalid or incompatible state is rejected explicitly.

### 7. Line 152 - if/elif in `module._find_metaqa_file` ([source](../../src/adapters/datasets/metaqa.py#L152))

- **When:** `direct.exists()`
- **True/success path:** return direct
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Availability branch: handles a missing file, artifact, record, or optional dependency.

### 8. Line 161 - conditional expression in `module._find_metaqa_file` ([source](../../src/adapters/datasets/metaqa.py#L161))

- **When:** `matches`
- **True/success path:** produce matches[0]
- **False/failure path:** produce None
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 9. Line 168 - if/elif in `module._read_kb` ([source](../../src/adapters/datasets/metaqa.py#L168))

- **When:** `len(parts) != 3`
- **True/success path:** skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 10. Line 175 - if/elif in `module._read_limited_lines` ([source](../../src/adapters/datasets/metaqa.py#L175))

- **When:** `not path.exists()`
- **True/success path:** raise FileNotFoundError(path)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Validation/fail-fast branch: invalid or incompatible state is rejected explicitly.

### 11. Line 181 - if/elif in `module._read_limited_lines` ([source](../../src/adapters/datasets/metaqa.py#L181))

- **When:** `stripped`
- **True/success path:** call lines.append(stripped)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 12. Line 183 - if/elif in `module._read_limited_lines` ([source](../../src/adapters/datasets/metaqa.py#L183))

- **When:** `limit is not None and len(lines) >= limit`
- **True/success path:** stop the current loop
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 13. Line 189 - if/elif in `module._read_optional_lines` ([source](../../src/adapters/datasets/metaqa.py#L189))

- **When:** `not path.exists()`
- **True/success path:** return []
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Availability branch: handles a missing file, artifact, record, or optional dependency.

## `src/adapters/datasets/multihop_rag.py`

Decisions in file: 1.

### 1. Line 84 - if/elif in `module._limited` ([source](../../src/adapters/datasets/multihop_rag.py#L84))

- **When:** `limit is None`
- **True/success path:** return dataset
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

## `src/adapters/datasets/paths.py`

Decisions in file: 6.

### 1. Line 9 - if/elif in `module.resolve_dataset_root` ([source](../../src/adapters/datasets/paths.py#L9))

- **When:** `root.is_absolute()`
- **True/success path:** return root
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 2. Line 11 - if/elif in `module.resolve_dataset_root` ([source](../../src/adapters/datasets/paths.py#L11))

- **When:** `root.exists()`
- **True/success path:** return root.resolve()
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Availability branch: handles a missing file, artifact, record, or optional dependency.

### 3. Line 15 - if/elif in `module.resolve_dataset_root` ([source](../../src/adapters/datasets/paths.py#L15))

- **When:** `project_root is None`
- **True/success path:** return root
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 4. Line 21 - conditional expression in `module._find_project_root` ([source](../../src/adapters/datasets/paths.py#L21))

- **When:** `start.is_dir()`
- **True/success path:** produce start
- **False/failure path:** produce start.parent
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 5. Line 23 - if/elif in `module._find_project_root` ([source](../../src/adapters/datasets/paths.py#L23))

- **When:** `(current / "pyproject.toml").exists()`
- **True/success path:** return current
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Availability branch: handles a missing file, artifact, record, or optional dependency.

### 6. Line 25 - if/elif in `module._find_project_root` ([source](../../src/adapters/datasets/paths.py#L25))

- **When:** `current.parent == current`
- **True/success path:** return None
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

## `src/adapters/datasets/registry.py`

Decisions in file: 3.

### 1. Line 13 - if/elif in `module.get_dataset_adapter` ([source](../../src/adapters/datasets/registry.py#L13))

- **When:** `normalized in {"multihop_rag", "multihoprag"}`
- **True/success path:** return MultiHopRAGDatasetAdapter(MultiHopRAGDatasetConfig(**kwargs))
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Configuration branch: selects behavior requested by runtime settings.

### 2. Line 15 - if/elif in `module.get_dataset_adapter` ([source](../../src/adapters/datasets/registry.py#L15))

- **When:** `normalized in {"2wiki", "2wiki_multihop_qa", "wiki_multihop_qa"}`
- **True/success path:** return WikiMultiHopQAAdapter(WikiMultiHopQAConfig(**kwargs))
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Configuration branch: selects behavior requested by runtime settings.

### 3. Line 17 - if/elif in `module.get_dataset_adapter` ([source](../../src/adapters/datasets/registry.py#L17))

- **When:** `normalized == "metaqa"`
- **True/success path:** return MetaQADatasetAdapter(MetaQADatasetConfig(**kwargs))
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Configuration branch: selects behavior requested by runtime settings.

## `src/adapters/datasets/wiki_multihop_qa.py`

Decisions in file: 2.

### 1. Line 35 - conditional expression in `module.WikiMultiHopQAAdapter.load` ([source](../../src/adapters/datasets/wiki_multihop_qa.py#L35))

- **When:** `limit_documents is not None`
- **True/success path:** produce limit_documents
- **False/failure path:** produce limit_eval_samples
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 2. Line 82 - if/elif in `module._limited` ([source](../../src/adapters/datasets/wiki_multihop_qa.py#L82))

- **When:** `limit is None`
- **True/success path:** return dataset
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

## `src/adapters/embedding/adapter.py`

Decisions in file: 1.

### 1. Line 25 - if/elif in `module.EmbeddingAdapter.embed_text` ([source](../../src/adapters/embedding/adapter.py#L25))

- **When:** `not result.vectors`
- **True/success path:** raise ValueError("Embedding provider returned no vectors")
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Validation/fail-fast branch: invalid or incompatible state is rejected explicitly.

## `src/adapters/embedding/cache.py`

Decisions in file: 8.

### 1. Line 38 - if/elif in `module.CachingEmbeddingAdapter.embed_texts` ([source](../../src/adapters/embedding/cache.py#L38))

- **When:** `not values`
- **True/success path:** return EmbeddingResult(vectors=[], model=self.model_name)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Configuration branch: selects behavior requested by runtime settings.

### 2. Line 45 - if/elif in `module.CachingEmbeddingAdapter.embed_texts` ([source](../../src/adapters/embedding/cache.py#L45))

- **When:** `key not in cached`
- **True/success path:** call missing_by_key.setdefault(key, value)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Cache branch: decides whether stored work can be reused or fresh work is required.

### 3. Line 49 - if/elif in `module.CachingEmbeddingAdapter.embed_texts` ([source](../../src/adapters/embedding/cache.py#L49))

- **When:** `missing_by_key`
- **True/success path:** set missing_keys = list(missing_by_key); set delegate_result = self.adapter.embed_texts( [missing_by_key[key] for key in missing_keys] ); evaluate a nested if decision; then 3 more statement(s)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Availability branch: handles a missing file, artifact, record, or optional dependency.

### 4. Line 54 - if/elif in `module.CachingEmbeddingAdapter.embed_texts` ([source](../../src/adapters/embedding/cache.py#L54))

- **When:** `len(delegate_result.vectors) != len(missing_keys)`
- **True/success path:** raise ValueError( "Embedding cache delegate returned a different vector count " f"({len(delegate_result.vectors)} != {len(missing_keys)})" )
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Validation/fail-fast branch: invalid or incompatible state is rejected explicitly.

### 5. Line 68 - conditional expression in `module.CachingEmbeddingAdapter.embed_texts` ([source](../../src/adapters/embedding/cache.py#L68))

- **When:** `delegate_result is not None`
- **True/success path:** produce dict(delegate_result.usage)
- **False/failure path:** produce {}
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 6. Line 77 - conditional expression in `module.CachingEmbeddingAdapter.embed_texts` ([source](../../src/adapters/embedding/cache.py#L77))

- **When:** `delegate_result is not None`
- **True/success path:** produce delegate_result.model
- **False/failure path:** produce self.model_name
- **Why it exists:** Configuration branch: selects behavior requested by runtime settings.

### 7. Line 101 - if/elif in `module.CachingEmbeddingAdapter._load_vectors` ([source](../../src/adapters/embedding/cache.py#L101))

- **When:** `not keys`
- **True/success path:** return {}
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 8. Line 119 - if/elif in `module.CachingEmbeddingAdapter._store_vectors` ([source](../../src/adapters/embedding/cache.py#L119))

- **When:** `not vectors`
- **True/success path:** return without a value
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

## `src/adapters/embedding/llama_cpp.py`

Decisions in file: 5.

### 1. Line 31 - if/elif in `module.LlamaCppEmbeddingAdapter.embed_texts` ([source](../../src/adapters/embedding/llama_cpp.py#L31))

- **When:** `not values`
- **True/success path:** return EmbeddingResult(vectors=[], model=self.config.model)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Configuration branch: selects behavior requested by runtime settings.

### 2. Line 39 - if/elif in `module.LlamaCppEmbeddingAdapter.embed_texts` ([source](../../src/adapters/embedding/llama_cpp.py#L39))

- **When:** `workers == 1`
- **True/success path:** set responses = [self._embed_batch(batch) for batch in batches]
- **False/failure path:** enter a context-managed operation
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 3. Line 73 - if/elif in `module.LlamaCppEmbeddingAdapter._embed_batch` ([source](../../src/adapters/embedding/llama_cpp.py#L73))

- **When:** `len(batch_vectors) != len(batch)`
- **True/success path:** raise ValueError( "llama.cpp returned a different embedding count " f"({len(batch_vectors)} != {len(batch)})" )
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Validation/fail-fast branch: invalid or incompatible state is rejected explicitly.

### 4. Line 88 - try/except in `module.LlamaCppEmbeddingAdapter._post` ([source](../../src/adapters/embedding/llama_cpp.py#L88))

- **When:** `the protected operation completes without a handled exception`
- **True/success path:** enter a context-managed operation
- **False/failure path:** on (TimeoutError, socket.timeout): raise TimeoutError( f"Timed out calling llama.cpp embeddings at {request.full_url}" ); on urllib.error.URLError: raise ConnectionError( f"Failed to call llama.cpp embeddings at {request.full_url}: {exc}" )
- **Why it exists:** Failure-handling branch: states the recovery, translation, cleanup, or propagation behavior.

### 5. Line 102 - if/elif in `module.LlamaCppEmbeddingAdapter._post` ([source](../../src/adapters/embedding/llama_cpp.py#L102))

- **When:** `not isinstance(value, dict)`
- **True/success path:** raise ValueError("llama.cpp embedding response must be an object")
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Validation/fail-fast branch: invalid or incompatible state is rejected explicitly.

## `src/adapters/embedding/ollama.py`

Decisions in file: 13.

### 1. Line 34 - if/elif in `module.OllamaEmbeddingAdapter.embed_texts` ([source](../../src/adapters/embedding/ollama.py#L34))

- **When:** `not texts`
- **True/success path:** return EmbeddingResult(vectors=[], model=self.config.model)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Configuration branch: selects behavior requested by runtime settings.

### 2. Line 44 - if/elif in `module.OllamaEmbeddingAdapter.embed_texts` ([source](../../src/adapters/embedding/ollama.py#L44))

- **When:** `len(batch_vectors) != len(batch)`
- **True/success path:** raise ValueError( f"Ollama returned {len(batch_vectors)} embeddings for {len(batch)} input texts" )
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Validation/fail-fast branch: invalid or incompatible state is rejected explicitly.

### 3. Line 65 - if/elif in `module.OllamaEmbeddingAdapter._embedding_payload` ([source](../../src/adapters/embedding/ollama.py#L65))

- **When:** `self.config.keep_alive is not None`
- **True/success path:** set payload['keep_alive'] = self.config.keep_alive
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Configuration branch: selects behavior requested by runtime settings.

### 4. Line 67 - if/elif in `module.OllamaEmbeddingAdapter._embedding_payload` ([source](../../src/adapters/embedding/ollama.py#L67))

- **When:** `self.config.truncate is not None`
- **True/success path:** set payload['truncate'] = self.config.truncate
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Configuration branch: selects behavior requested by runtime settings.

### 5. Line 69 - if/elif in `module.OllamaEmbeddingAdapter._embedding_payload` ([source](../../src/adapters/embedding/ollama.py#L69))

- **When:** `self.config.options`
- **True/success path:** set payload['options'] = self.config.options
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Configuration branch: selects behavior requested by runtime settings.

### 6. Line 75 - if/elif in `module.OllamaEmbeddingAdapter._batches` ([source](../../src/adapters/embedding/ollama.py#L75))

- **When:** `batch_size is None`
- **True/success path:** yield list(texts); return without a value
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 7. Line 78 - if/elif in `module.OllamaEmbeddingAdapter._batches` ([source](../../src/adapters/embedding/ollama.py#L78))

- **When:** `batch_size < 1`
- **True/success path:** raise ValueError("Ollama embedding batch_size must be at least 1 or None")
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Validation/fail-fast branch: invalid or incompatible state is rejected explicitly.

### 8. Line 92 - try/except in `module.OllamaEmbeddingAdapter._post_json` ([source](../../src/adapters/embedding/ollama.py#L92))

- **When:** `the protected operation completes without a handled exception`
- **True/success path:** enter a context-managed operation
- **False/failure path:** on (TimeoutError, socket.timeout): set input_count = len(payload.get("input") or []); raise TimeoutError( "Timed out calling Ollama " f"model={self.config.model!r} endpoint={url!r} " f"after {self.config.timeout_seconds}s for {input_count} input texts. " "Lower OllamaEmbeddingConfig.batch_size or increase timeout_seconds." ); on urllib.error.URLError: raise ConnectionError(f"Failed to call Ollama at {url}: {exc}")
- **Why it exists:** Failure-handling branch: states the recovery, translation, cleanup, or propagation behavior.

### 9. Line 108 - if/elif in `module._vectors_from_ollama` ([source](../../src/adapters/embedding/ollama.py#L108))

- **When:** `"embeddings" in raw`
- **True/success path:** return [[float(value) for value in vector] for vector in raw["embeddings"]]
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 10. Line 110 - if/elif in `module._vectors_from_ollama` ([source](../../src/adapters/embedding/ollama.py#L110))

- **When:** `"embedding" in raw`
- **True/success path:** return [[float(value) for value in raw["embedding"]]]
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 11. Line 121 - if/elif in `module._merge_raw_responses` ([source](../../src/adapters/embedding/ollama.py#L121))

- **When:** `not responses`
- **True/success path:** return {"model": fallback_model}
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Configuration branch: selects behavior requested by runtime settings.

### 12. Line 123 - if/elif in `module._merge_raw_responses` ([source](../../src/adapters/embedding/ollama.py#L123))

- **When:** `len(responses) == 1`
- **True/success path:** return responses[0]
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 13. Line 136 - if/elif in `module._merge_usage` ([source](../../src/adapters/embedding/ollama.py#L136))

- **When:** `isinstance(value, (int, float))`
- **True/success path:** set merged[key] = merged.get(key, 0) + value
- **False/failure path:** set merged[key] = value
- **Why it exists:** Input-shape branch: normalizes more than one supported representation.

## `src/adapters/llm/adapter.py`

Decisions in file: 2.

### 1. Line 18 - if/elif in `module.ChatMessage.as_dict` ([source](../../src/adapters/llm/adapter.py#L18))

- **When:** `self.name`
- **True/success path:** set payload['name'] = self.name
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 2. Line 52 - if/elif in `module.LLM.chat` ([source](../../src/adapters/llm/adapter.py#L52))

- **When:** `message.role == "system"`
- **True/success path:** set system_prompt = message.content
- **False/failure path:** call prompt_parts.append(f"{message.role.upper()}: {message.content}")
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

## `src/adapters/llm/ollama.py`

Decisions in file: 6.

### 1. Line 44 - if/elif in `module.OllamaLLM.generate` ([source](../../src/adapters/llm/ollama.py#L44))

- **When:** `system_prompt`
- **True/success path:** set payload['system'] = system_prompt
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 2. Line 46 - if/elif in `module.OllamaLLM.generate` ([source](../../src/adapters/llm/ollama.py#L46))

- **When:** `self.config.keep_alive`
- **True/success path:** set payload['keep_alive'] = self.config.keep_alive
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Configuration branch: selects behavior requested by runtime settings.

### 3. Line 68 - if/elif in `module.OllamaLLM.chat` ([source](../../src/adapters/llm/ollama.py#L68))

- **When:** `self.config.keep_alive`
- **True/success path:** set payload['keep_alive'] = self.config.keep_alive
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Configuration branch: selects behavior requested by runtime settings.

### 4. Line 82 - if/elif in `module.OllamaLLM._options` ([source](../../src/adapters/llm/ollama.py#L82))

- **When:** `self.config.temperature is not None`
- **True/success path:** set options['temperature'] = self.config.temperature
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Configuration branch: selects behavior requested by runtime settings.

### 5. Line 84 - if/elif in `module.OllamaLLM._options` ([source](../../src/adapters/llm/ollama.py#L84))

- **When:** `self.config.num_predict is not None`
- **True/success path:** set options['num_predict'] = self.config.num_predict
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Configuration branch: selects behavior requested by runtime settings.

### 6. Line 99 - try/except in `module.OllamaLLM._post_json` ([source](../../src/adapters/llm/ollama.py#L99))

- **When:** `the protected operation completes without a handled exception`
- **True/success path:** enter a context-managed operation
- **False/failure path:** on urllib.error.URLError: raise ConnectionError(f"Failed to call Ollama at {url}: {exc}")
- **Why it exists:** Failure-handling branch: states the recovery, translation, cleanup, or propagation behavior.

## `src/adapters/storage/graph_store/in_memory.py`

Decisions in file: 17.

### 1. Line 28 - if/elif in `module.InMemoryGraphStore.upsert_node` ([source](../../src/adapters/storage/graph_store/in_memory.py#L28))

- **When:** `existing is None`
- **True/success path:** set self._nodes[node.id] = node; return without a value
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 2. Line 37 - if/elif in `module.InMemoryGraphStore.upsert_edge` ([source](../../src/adapters/storage/graph_store/in_memory.py#L37))

- **When:** `edge.source_id not in self._nodes`
- **True/success path:** call self.upsert_node(GraphNode(id=edge.source_id))
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 3. Line 39 - if/elif in `module.InMemoryGraphStore.upsert_edge` ([source](../../src/adapters/storage/graph_store/in_memory.py#L39))

- **When:** `edge.target_id not in self._nodes`
- **True/success path:** call self.upsert_node(GraphNode(id=edge.target_id))
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 4. Line 43 - if/elif in `module.InMemoryGraphStore.upsert_edge` ([source](../../src/adapters/storage/graph_store/in_memory.py#L43))

- **When:** `previous is not None`
- **True/success path:** call self._outgoing[previous.source_id].discard(previous.id); call self._incoming[previous.target_id].discard(previous.id)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 5. Line 63 - if/elif in `module.InMemoryGraphStore.get_neighbors` ([source](../../src/adapters/storage/graph_store/in_memory.py#L63))

- **When:** `depth < 1 or not node_ids`
- **True/success path:** return GraphNeighborhood(seed_ids=tuple(str(node_id) for node_id in node_ids))
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Entity-linking branch: changes behavior according to whether an exact graph seed is available.

### 6. Line 66 - conditional expression in `module.InMemoryGraphStore.get_neighbors` ([source](../../src/adapters/storage/graph_store/in_memory.py#L66))

- **When:** `edge_types`
- **True/success path:** produce {edge_type.upper() for edge_type in edge_types}
- **False/failure path:** produce None
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 7. Line 75 - if/elif in `module.InMemoryGraphStore.get_neighbors` ([source](../../src/adapters/storage/graph_store/in_memory.py#L75))

- **When:** `current_depth >= depth`
- **True/success path:** skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 8. Line 80 - if/elif in `module.InMemoryGraphStore.get_neighbors` ([source](../../src/adapters/storage/graph_store/in_memory.py#L80))

- **When:** `normalized_types and edge.type not in normalized_types`
- **True/success path:** skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 9. Line 84 - conditional expression in `module.InMemoryGraphStore.get_neighbors` ([source](../../src/adapters/storage/graph_store/in_memory.py#L84))

- **When:** `edge.source_id == current_id`
- **True/success path:** produce edge.target_id
- **False/failure path:** produce edge.source_id
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 10. Line 85 - if/elif in `module.InMemoryGraphStore.get_neighbors` ([source](../../src/adapters/storage/graph_store/in_memory.py#L85))

- **When:** `next_id not in visited_nodes`
- **True/success path:** call visited_nodes.add(next_id); call ordered_node_ids.append(next_id); call queue.append((next_id, current_depth + 1)); then 1 more statement(s)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 11. Line 89 - if/elif in `module.InMemoryGraphStore.get_neighbors` ([source](../../src/adapters/storage/graph_store/in_memory.py#L89))

- **When:** `len(visited_nodes) >= limit`
- **True/success path:** stop the current loop
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 12. Line 114 - conditional expression in `module.InMemoryGraphStore.search_nodes` ([source](../../src/adapters/storage/graph_store/in_memory.py#L114))

- **When:** `labels`
- **True/success path:** produce {label.lower() for label in labels}
- **False/failure path:** produce None
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 13. Line 118 - if/elif in `module.InMemoryGraphStore.search_nodes` ([source](../../src/adapters/storage/graph_store/in_memory.py#L118))

- **When:** `normalized_labels and not ({label.lower() for label in node.labels} & normalized_labels)`
- **True/success path:** skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 14. Line 128 - if/elif in `module.InMemoryGraphStore.search_nodes` ([source](../../src/adapters/storage/graph_store/in_memory.py#L128))

- **When:** `not needle or needle in haystack`
- **True/success path:** call matches.append(node); evaluate a nested if decision
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 15. Line 130 - if/elif in `module.InMemoryGraphStore.search_nodes` ([source](../../src/adapters/storage/graph_store/in_memory.py#L130))

- **When:** `len(matches) >= limit`
- **True/success path:** stop the current loop
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 16. Line 152 - if/elif in `module.InMemoryGraphStore._edge_ids_for_direction` ([source](../../src/adapters/storage/graph_store/in_memory.py#L152))

- **When:** `direction == "out"`
- **True/success path:** return sorted(self._outgoing.get(node_id, set()))
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 17. Line 154 - if/elif in `module.InMemoryGraphStore._edge_ids_for_direction` ([source](../../src/adapters/storage/graph_store/in_memory.py#L154))

- **When:** `direction == "in"`
- **True/success path:** return sorted(self._incoming.get(node_id, set()))
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

## `src/adapters/storage/graph_store/neo4j.py`

Decisions in file: 8.

### 1. Line 31 - try/except in `module.Neo4jGraphStore.__init__` ([source](../../src/adapters/storage/graph_store/neo4j.py#L31))

- **When:** `the protected operation completes without a handled exception`
- **True/success path:** from neo4j import GraphDatabase
- **False/failure path:** on ImportError: raise ImportError( "Neo4jGraphStore requires the 'neo4j' package. Install it with: pip install neo4j" )
- **Why it exists:** Failure-handling branch: states the recovery, translation, cleanup, or propagation behavior.

### 2. Line 68 - if/elif in `module.Neo4jGraphStore.get_node` ([source](../../src/adapters/storage/graph_store/neo4j.py#L68))

- **When:** `not records`
- **True/success path:** return None
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 3. Line 81 - if/elif in `module.Neo4jGraphStore.get_neighbors` ([source](../../src/adapters/storage/graph_store/neo4j.py#L81))

- **When:** `depth < 1 or not node_ids`
- **True/success path:** return GraphNeighborhood(seed_ids=tuple(str(node_id) for node_id in node_ids))
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Entity-linking branch: changes behavior according to whether an exact graph seed is available.

### 4. Line 90 - if/elif in `module.Neo4jGraphStore.get_neighbors` ([source](../../src/adapters/storage/graph_store/neo4j.py#L90))

- **When:** `edge_types`
- **True/success path:** set edge_type_filter = "AND all(rel IN relationships(path) WHERE type(rel) IN $edge_types)"; set parameters['edge_types'] = [edge_type.upper() for edge_type in edge_types]
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 5. Line 128 - if/elif in `module.Neo4jGraphStore.search_nodes` ([source](../../src/adapters/storage/graph_store/neo4j.py#L128))

- **When:** `labels`
- **True/success path:** set label_filter = "AND any(label IN labels(n) WHERE label IN $labels)"; set parameters['labels'] = list(labels)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 6. Line 161 - if/elif in `module._safe_identifier` ([source](../../src/adapters/storage/graph_store/neo4j.py#L161))

- **When:** `not _IDENTIFIER_RE.match(normalized)`
- **True/success path:** raise ValueError(f"Unsafe Cypher identifier: {value}")
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Validation/fail-fast branch: invalid or incompatible state is rejected explicitly.

### 7. Line 167 - if/elif in `module._relationship_pattern` ([source](../../src/adapters/storage/graph_store/neo4j.py#L167))

- **When:** `direction == "out"`
- **True/success path:** return f"-[*1..{depth}]->"
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 8. Line 169 - if/elif in `module._relationship_pattern` ([source](../../src/adapters/storage/graph_store/neo4j.py#L169))

- **When:** `direction == "in"`
- **True/success path:** return f"<-[*1..{depth}]-"
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

## `src/adapters/storage/vector_store/in_memory.py`

Decisions in file: 5.

### 1. Line 37 - if/elif in `module.InMemoryVectorStore.search` ([source](../../src/adapters/storage/vector_store/in_memory.py#L37))

- **When:** `filters and not _matches_filters(document.metadata, filters)`
- **True/success path:** skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 2. Line 56 - if/elif in `module.InMemoryVectorStore._validate_dimension` ([source](../../src/adapters/storage/vector_store/in_memory.py#L56))

- **When:** `not vector`
- **True/success path:** raise ValueError("Vector cannot be empty")
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Validation/fail-fast branch: invalid or incompatible state is rejected explicitly.

### 3. Line 58 - if/elif in `module.InMemoryVectorStore._validate_dimension` ([source](../../src/adapters/storage/vector_store/in_memory.py#L58))

- **When:** `self._dimension is None`
- **True/success path:** set self._dimension = len(vector); return without a value
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 4. Line 61 - if/elif in `module.InMemoryVectorStore._validate_dimension` ([source](../../src/adapters/storage/vector_store/in_memory.py#L61))

- **When:** `len(vector) != self._dimension`
- **True/success path:** raise ValueError( f"Vector dimension mismatch: expected {self._dimension}, got {len(vector)}" )
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Validation/fail-fast branch: invalid or incompatible state is rejected explicitly.

### 5. Line 75 - if/elif in `module._cosine_similarity` ([source](../../src/adapters/storage/vector_store/in_memory.py#L75))

- **When:** `left_norm == 0.0 or right_norm == 0.0`
- **True/success path:** return 0.0
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

## `src/adapters/storage/vector_store/numpy_store.py`

Decisions in file: 31.

### 1. Line 29 - conditional expression in `module.NumpyVectorStore.__init__` ([source](../../src/adapters/storage/vector_store/numpy_store.py#L29))

- **When:** `cache_directory`
- **True/success path:** produce Path(cache_directory)
- **False/failure path:** produce None
- **Why it exists:** Cache branch: decides whether stored work can be reused or fresh work is required.

### 2. Line 37 - if/elif in `module.NumpyVectorStore.__init__` ([source](../../src/adapters/storage/vector_store/numpy_store.py#L37))

- **When:** `self.cache_directory is not None`
- **True/success path:** call self._load_cache()
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Cache branch: decides whether stored work can be reused or fresh work is required.

### 3. Line 50 - if/elif in `module.NumpyVectorStore.upsert_many` ([source](../../src/adapters/storage/vector_store/numpy_store.py#L50))

- **When:** `not values`
- **True/success path:** return without a value
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 4. Line 53 - if/elif in `module.NumpyVectorStore.upsert_many` ([source](../../src/adapters/storage/vector_store/numpy_store.py#L53))

- **When:** `matrix.ndim != 2 or matrix.shape[1] == 0`
- **True/success path:** raise ValueError("Vectors must be a non-empty two-dimensional matrix")
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Validation/fail-fast branch: invalid or incompatible state is rejected explicitly.

### 5. Line 64 - if/elif in `module.NumpyVectorStore.upsert_many` ([source](../../src/adapters/storage/vector_store/numpy_store.py#L64))

- **When:** `any(position is not None for position in replacement_positions)`
- **True/success path:** set mutable = self._materialize(copy=True); set new_documents = []; set new_rows = []; then 4 more statement(s)
- **False/failure path:** set start = len(self._documents); iterate with offset, document; call self._pending_matrices.append( np.ascontiguousarray(matrix, dtype=np.float32) )
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 6. Line 70 - if/elif in `module.NumpyVectorStore.upsert_many` ([source](../../src/adapters/storage/vector_store/numpy_store.py#L70))

- **When:** `position is None`
- **True/success path:** set self._positions[stored.id] = len(self._documents) + len(new_documents); call new_documents.append(stored); call new_rows.append(row)
- **False/failure path:** set self._documents[position] = stored; set mutable[position] = row
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 7. Line 77 - if/elif in `module.NumpyVectorStore.upsert_many` ([source](../../src/adapters/storage/vector_store/numpy_store.py#L77))

- **When:** `new_rows`
- **True/success path:** set mutable = np.vstack( [mutable, np.asarray(new_rows, dtype=np.float32)] ); call self._documents.extend(new_documents)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 8. Line 109 - if/elif in `module.NumpyVectorStore.search` ([source](../../src/adapters/storage/vector_store/numpy_store.py#L109))

- **When:** `limit <= 0 or not self._documents`
- **True/success path:** return []
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 9. Line 113 - if/elif in `module.NumpyVectorStore.search` ([source](../../src/adapters/storage/vector_store/numpy_store.py#L113))

- **When:** `query.ndim != 1 or query.size == 0`
- **True/success path:** return []
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 10. Line 117 - if/elif in `module.NumpyVectorStore.search` ([source](../../src/adapters/storage/vector_store/numpy_store.py#L117))

- **When:** `norm == 0.0`
- **True/success path:** return []
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 11. Line 121 - if/elif in `module.NumpyVectorStore.search` ([source](../../src/adapters/storage/vector_store/numpy_store.py#L121))

- **When:** `filters`
- **True/success path:** set candidate_positions = np.asarray( [ position for position, document in enumerate(self._documents) if _matches_filters(document.metadata, filters) ], dtype=np.int64, ); evaluate a nested if decision; set candidate_scores = matrix[candidate_positions] @ normalized_query; then 3 more statement(s)
- **False/failure path:** set all_scores = matrix @ normalized_query; set positions = _top_positions(all_scores, limit); set scores = all_scores[positions]
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 12. Line 130 - if/elif in `module.NumpyVectorStore.search` ([source](../../src/adapters/storage/vector_store/numpy_store.py#L130))

- **When:** `candidate_positions.size == 0`
- **True/success path:** return []
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 13. Line 155 - if/elif in `module.NumpyVectorStore.get` ([source](../../src/adapters/storage/vector_store/numpy_store.py#L155))

- **When:** `position is None`
- **True/success path:** return None
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 14. Line 168 - if/elif in `module.NumpyVectorStore.delete` ([source](../../src/adapters/storage/vector_store/numpy_store.py#L168))

- **When:** `position is None`
- **True/success path:** return without a value
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 15. Line 191 - if/elif in `module.NumpyVectorStore.flush` ([source](../../src/adapters/storage/vector_store/numpy_store.py#L191))

- **When:** `self.cache_directory is None or not self._dirty`
- **True/success path:** return without a value
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Cache branch: decides whether stored work can be reused or fresh work is required.

### 16. Line 245 - if/elif in `module.NumpyVectorStore._materialize` ([source](../../src/adapters/storage/vector_store/numpy_store.py#L245))

- **When:** `self._pending_matrices`
- **True/success path:** set matrices = [ *([self._matrix] if self._matrix is not None else []), *self._pending_matrices, ]; set self._matrix = np.ascontiguousarray( np.vstack(matrices), dtype=np.float32 ); call self._pending_matrices.clear()
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 17. Line 247 - conditional expression in `module.NumpyVectorStore._materialize` ([source](../../src/adapters/storage/vector_store/numpy_store.py#L247))

- **When:** `self._matrix is not None`
- **True/success path:** produce [self._matrix]
- **False/failure path:** produce []
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 18. Line 254 - if/elif in `module.NumpyVectorStore._materialize` ([source](../../src/adapters/storage/vector_store/numpy_store.py#L254))

- **When:** `self._matrix is None`
- **True/success path:** set dimension = int(self._dimension or 0); set self._matrix = np.empty((0, dimension), dtype=np.float32)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 19. Line 257 - conditional expression in `module.NumpyVectorStore._materialize` ([source](../../src/adapters/storage/vector_store/numpy_store.py#L257))

- **When:** `copy`
- **True/success path:** produce np.array(self._matrix, copy=True)
- **False/failure path:** produce self._matrix
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 20. Line 260 - if/elif in `module.NumpyVectorStore._validate_dimension` ([source](../../src/adapters/storage/vector_store/numpy_store.py#L260))

- **When:** `dimension <= 0`
- **True/success path:** raise ValueError("Vector dimension must be positive")
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Validation/fail-fast branch: invalid or incompatible state is rejected explicitly.

### 21. Line 262 - if/elif in `module.NumpyVectorStore._validate_dimension` ([source](../../src/adapters/storage/vector_store/numpy_store.py#L262))

- **When:** `self._dimension is None`
- **True/success path:** set self._dimension = dimension; return without a value
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 22. Line 265 - if/elif in `module.NumpyVectorStore._validate_dimension` ([source](../../src/adapters/storage/vector_store/numpy_store.py#L265))

- **When:** `dimension != self._dimension`
- **True/success path:** raise ValueError( f"Vector dimension mismatch: expected {self._dimension}, got {dimension}" )
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Validation/fail-fast branch: invalid or incompatible state is rejected explicitly.

### 23. Line 272 - if/elif in `module.NumpyVectorStore._load_cache` ([source](../../src/adapters/storage/vector_store/numpy_store.py#L272))

- **When:** `directory is None`
- **True/success path:** return without a value
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 24. Line 277 - if/elif in `module.NumpyVectorStore._load_cache` ([source](../../src/adapters/storage/vector_store/numpy_store.py#L277))

- **When:** `not (vectors_path.exists() and documents_path.exists() and manifest_path.exists())`
- **True/success path:** return without a value
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Availability branch: handles a missing file, artifact, record, or optional dependency.

### 25. Line 279 - try/except in `module.NumpyVectorStore._load_cache` ([source](../../src/adapters/storage/vector_store/numpy_store.py#L279))

- **When:** `the protected operation completes without a handled exception`
- **True/success path:** set manifest = json.loads(manifest_path.read_text(encoding="utf-8")); evaluate a nested if decision; set matrix = np.load(vectors_path, mmap_mode="r"); then 6 more statement(s)
- **False/failure path:** on (OSError, ValueError, TypeError, json.JSONDecodeError): return without a value
- **Why it exists:** Failure-handling branch: states the recovery, translation, cleanup, or propagation behavior.

### 26. Line 281 - if/elif in `module.NumpyVectorStore._load_cache` ([source](../../src/adapters/storage/vector_store/numpy_store.py#L281))

- **When:** `int(manifest.get("format_version", -1)) != _FORMAT_VERSION`
- **True/success path:** return without a value
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 27. Line 287 - if/elif in `module.NumpyVectorStore._load_cache` ([source](../../src/adapters/storage/vector_store/numpy_store.py#L287))

- **When:** `not line.strip()`
- **True/success path:** skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 28. Line 298 - if/elif in `module.NumpyVectorStore._load_cache` ([source](../../src/adapters/storage/vector_store/numpy_store.py#L298))

- **When:** `matrix.ndim != 2 or matrix.shape[0] != len(documents)`
- **True/success path:** return without a value
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 29. Line 302 - if/elif in `module.NumpyVectorStore._load_cache` ([source](../../src/adapters/storage/vector_store/numpy_store.py#L302))

- **When:** `matrix.shape != (expected_count, expected_dimension)`
- **True/success path:** return without a value
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 30. Line 333 - if/elif in `module._top_positions` ([source](../../src/adapters/storage/vector_store/numpy_store.py#L333))

- **When:** `count == 0`
- **True/success path:** return np.asarray([], dtype=np.int64)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 31. Line 335 - if/elif in `module._top_positions` ([source](../../src/adapters/storage/vector_store/numpy_store.py#L335))

- **When:** `count == scores.shape[0]`
- **True/success path:** return np.arange(scores.shape[0], dtype=np.int64)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

## `src/adapters/storage/vector_store/qdrant.py`

Decisions in file: 8.

### 1. Line 29 - try/except in `module.QdrantVectorStore.__init__` ([source](../../src/adapters/storage/vector_store/qdrant.py#L29))

- **When:** `the protected operation completes without a handled exception`
- **True/success path:** from qdrant_client import QdrantClient, models
- **False/failure path:** on ImportError: raise ImportError( "QdrantVectorStore requires 'qdrant-client'. Install it with: pip install qdrant-client" )
- **Why it exists:** Failure-handling branch: states the recovery, translation, cleanup, or propagation behavior.

### 2. Line 41 - if/elif in `module.QdrantVectorStore.__init__` ([source](../../src/adapters/storage/vector_store/qdrant.py#L41))

- **When:** `config.recreate_collection`
- **True/success path:** call self._client.delete_collection(collection_name=config.collection_name)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Configuration branch: selects behavior requested by runtime settings.

### 3. Line 43 - if/elif in `module.QdrantVectorStore.__init__` ([source](../../src/adapters/storage/vector_store/qdrant.py#L43))

- **When:** `config.vector_size is not None`
- **True/success path:** call self._ensure_collection(config.vector_size)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Configuration branch: selects behavior requested by runtime settings.

### 4. Line 71 - if/elif in `module.QdrantVectorStore.search` ([source](../../src/adapters/storage/vector_store/qdrant.py#L71))

- **When:** `hasattr(self._client, "query_points")`
- **True/success path:** set response = self._client.query_points( collection_name=self.config.collection_name, query=query_vector, query_filter=query_filter, limit=limit, with_payload=True, ); set points = response.points
- **False/failure path:** set points = self._client.search( collection_name=self.config.collection_name, query_vector=query_vector, query_filter=query_filter, limit=limit, with_payload=True, )
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 5. Line 98 - if/elif in `module.QdrantVectorStore.get` ([source](../../src/adapters/storage/vector_store/qdrant.py#L98))

- **When:** `not points`
- **True/success path:** return None
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 6. Line 119 - if/elif in `module.QdrantVectorStore.close` ([source](../../src/adapters/storage/vector_store/qdrant.py#L119))

- **When:** `callable(close)`
- **True/success path:** call close()
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 7. Line 124 - if/elif in `module.QdrantVectorStore._ensure_collection` ([source](../../src/adapters/storage/vector_store/qdrant.py#L124))

- **When:** `exists`
- **True/success path:** return without a value
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Availability branch: handles a missing file, artifact, record, or optional dependency.

### 8. Line 142 - if/elif in `module._build_filter` ([source](../../src/adapters/storage/vector_store/qdrant.py#L142))

- **When:** `not filters`
- **True/success path:** return None
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

## `src/compute_eval/in_memory.py`

Decisions in file: 5.

### 1. Line 29 - conditional expression in `module.InMemoryComputeTracker.track` ([source](../../src/compute_eval/in_memory.py#L29))

- **When:** `self.namespace`
- **True/success path:** produce f"{self.namespace}.{stage}"
- **False/failure path:** produce stage
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 2. Line 31 - try/except in `module.InMemoryComputeTracker.track` ([source](../../src/compute_eval/in_memory.py#L31))

- **When:** `the protected operation completes without a handled exception`
- **True/success path:** yield
- **False/failure path:** propagate any exception; always: set elapsed_ms = (time.perf_counter() - started) * 1000; set metric = OperationMetric( stage=namespaced_stage, elapsed_ms=elapsed_ms, metadata=dict(metadata or {}), ); call self.metrics.append(metric); then 1 more statement(s)
- **Why it exists:** Failure-handling branch: states the recovery, translation, cleanup, or propagation behavior.

### 3. Line 41 - if/elif in `module.InMemoryComputeTracker.track` ([source](../../src/compute_eval/in_memory.py#L41))

- **When:** `self.log_stages`
- **True/success path:** call self._logger.info( "stage=%s elapsed_ms=%.2f metadata=%s", namespaced_stage, elapsed_ms, metric.metadata, )
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 4. Line 50 - conditional expression in `module.InMemoryComputeTracker.add_count` ([source](../../src/compute_eval/in_memory.py#L50))

- **When:** `self.namespace`
- **True/success path:** produce f"{self.namespace}.{name}"
- **False/failure path:** produce name
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 5. Line 54 - conditional expression in `module.InMemoryComputeTracker.set_value` ([source](../../src/compute_eval/in_memory.py#L54))

- **When:** `self.namespace`
- **True/success path:** produce f"{self.namespace}.{name}"
- **False/failure path:** produce name
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

## `src/evaluation/cache.py`

Decisions in file: 5.

### 1. Line 22 - if/elif in `module.EvaluationCache.load` ([source](../../src/evaluation/cache.py#L22))

- **When:** `not path.exists()`
- **True/success path:** return {}
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Availability branch: handles a missing file, artifact, record, or optional dependency.

### 2. Line 27 - if/elif in `module.EvaluationCache.load` ([source](../../src/evaluation/cache.py#L27))

- **When:** `not line.strip()`
- **True/success path:** skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 3. Line 29 - try/except in `module.EvaluationCache.load` ([source](../../src/evaluation/cache.py#L29))

- **When:** `the protected operation completes without a handled exception`
- **True/success path:** set payload = json.loads(line)
- **False/failure path:** on json.JSONDecodeError: skip to the next loop item
- **Why it exists:** Failure-handling branch: states the recovery, translation, cleanup, or propagation behavior.

### 4. Line 35 - if/elif in `module.EvaluationCache.load` ([source](../../src/evaluation/cache.py#L35))

- **When:** `payload.get("schema_version") != EVALUATION_SCHEMA_VERSION`
- **True/success path:** skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 5. Line 38 - if/elif in `module.EvaluationCache.load` ([source](../../src/evaluation/cache.py#L38))

- **When:** `key`
- **True/success path:** set result[key] = RetrievalRecord.from_dict(payload["record"])
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

## `src/evaluation/core.py`

Decisions in file: 31.

### 1. Line 97 - if/elif in `module.answer_kind` ([source](../../src/evaluation/core.py#L97))

- **When:** `normalized and all(answer in _BOOLEAN for answer in normalized)`
- **True/success path:** return "boolean"
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 2. Line 99 - if/elif in `module.answer_kind` ([source](../../src/evaluation/core.py#L99))

- **When:** `any("insufficient information" in answer for answer in normalized)`
- **True/success path:** return "null"
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 3. Line 105 - if/elif in `module.exact_match` ([source](../../src/evaluation/core.py#L105))

- **When:** `not prediction.strip()`
- **True/success path:** return None
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 4. Line 112 - if/elif in `module.token_f1` ([source](../../src/evaluation/core.py#L112))

- **When:** `not prediction.strip()`
- **True/success path:** return None
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 5. Line 115 - if/elif in `module.token_f1` ([source](../../src/evaluation/core.py#L115))

- **When:** `not prediction_tokens`
- **True/success path:** return 0.0
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 6. Line 122 - if/elif in `module.token_f1` ([source](../../src/evaluation/core.py#L122))

- **When:** `not answer_tokens or overlap == 0`
- **True/success path:** call scores.append(0.0); skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 7. Line 132 - if/elif in `module.boolean_accuracy` ([source](../../src/evaluation/core.py#L132))

- **When:** `answer_kind(answers) != "boolean" or not prediction.strip()`
- **True/success path:** return None
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 8. Line 135 - if/elif in `module.boolean_accuracy` ([source](../../src/evaluation/core.py#L135))

- **When:** `predicted is None`
- **True/success path:** return 0.0
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 9. Line 142 - if/elif in `module.context_answer_recall` ([source](../../src/evaluation/core.py#L142))

- **When:** `answer_kind(answers) != "span"`
- **True/success path:** return None
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 10. Line 151 - if/elif in `module.gold_evidence_items` ([source](../../src/evaluation/core.py#L151))

- **When:** `evidence_list`
- **True/success path:** set result = []; iterate with evidence; return result
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 11. Line 154 - if/elif in `module.gold_evidence_items` ([source](../../src/evaluation/core.py#L154))

- **When:** `not isinstance(evidence, dict)`
- **True/success path:** skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Input-shape branch: normalizes more than one supported representation.

### 12. Line 170 - conditional expression in `module.gold_evidence_items` ([source](../../src/evaluation/core.py#L170))

- **When:** `isinstance(supporting, dict)`
- **True/success path:** produce supporting.get("title")
- **False/failure path:** produce []
- **Why it exists:** Input-shape branch: normalizes more than one supported representation.

### 13. Line 171 - if/elif in `module.gold_evidence_items` ([source](../../src/evaluation/core.py#L171))

- **When:** `titles`
- **True/success path:** return [ GoldEvidenceItem( identifiers={_normalize_identifier(title)}, texts=[str(title)], ) for title in dict.fromkeys(str(title) for title in titles) ]
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 14. Line 181 - if/elif in `module.gold_evidence_items` ([source](../../src/evaluation/core.py#L181))

- **When:** `evidences`
- **True/success path:** return [ GoldEvidenceItem(texts=[" ".join(str(part) for part in evidence)]) for evidence in evidences if evidence ]
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 15. Line 188 - if/elif in `module.gold_evidence_items` ([source](../../src/evaluation/core.py#L188))

- **When:** `answer_kind(sample.answers) == "span"`
- **True/success path:** return [GoldEvidenceItem(texts=[answer]) for answer in sample.answers if answer]
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 16. Line 329 - if/elif in `module._extract_boolean` ([source](../../src/evaluation/core.py#L329))

- **When:** `not found or len(set(found)) > 1`
- **True/success path:** return None
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Availability branch: handles a missing file, artifact, record, or optional dependency.

### 17. Line 338 - if/elif in `module._evidence_recall` ([source](../../src/evaluation/core.py#L338))

- **When:** `not gold_items`
- **True/success path:** return None
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 18. Line 348 - if/elif in `module._evidence_mrr` ([source](../../src/evaluation/core.py#L348))

- **When:** `not gold_items`
- **True/success path:** return None
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 19. Line 351 - if/elif in `module._evidence_mrr` ([source](../../src/evaluation/core.py#L351))

- **When:** `any(_unit_matches(item, unit) for item in gold_items)`
- **True/success path:** return 1.0 / rank
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 20. Line 368 - if/elif in `module._unit_matches` ([source](../../src/evaluation/core.py#L368))

- **When:** `item.identifiers & ({unit_id} | aliases)`
- **True/success path:** return True
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 21. Line 373 - if/elif in `module._unit_matches` ([source](../../src/evaluation/core.py#L373))

- **When:** `len(needle) >= 4 and needle in haystack`
- **True/success path:** return True
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 22. Line 382 - if/elif in `module._answer_recall_at_k` ([source](../../src/evaluation/core.py#L382))

- **When:** `answer_kind(answers) != "span"`
- **True/success path:** return None
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 23. Line 389 - if/elif in `module._identifier_recall` ([source](../../src/evaluation/core.py#L389))

- **When:** `not gold`
- **True/success path:** return None
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 24. Line 396 - if/elif in `module._identifier_mrr` ([source](../../src/evaluation/core.py#L396))

- **When:** `not gold`
- **True/success path:** return None
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 25. Line 400 - if/elif in `module._identifier_mrr` ([source](../../src/evaluation/core.py#L400))

- **When:** `value in gold_set`
- **True/success path:** return 1.0 / rank
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 26. Line 411 - conditional expression in `module._mean` ([source](../../src/evaluation/core.py#L411))

- **When:** `numeric`
- **True/success path:** produce sum(numeric) / len(numeric)
- **False/failure path:** produce None
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 27. Line 416 - if/elif in `module._percentile` ([source](../../src/evaluation/core.py#L416))

- **When:** `not numeric`
- **True/success path:** return None
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 28. Line 423 - if/elif in `module._jsonable` ([source](../../src/evaluation/core.py#L423))

- **When:** `is_dataclass(value)`
- **True/success path:** return _jsonable(asdict(value))
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 29. Line 425 - if/elif in `module._jsonable` ([source](../../src/evaluation/core.py#L425))

- **When:** `isinstance(value, dict)`
- **True/success path:** return {str(key): _jsonable(item) for key, item in value.items()}
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Input-shape branch: normalizes more than one supported representation.

### 30. Line 427 - if/elif in `module._jsonable` ([source](../../src/evaluation/core.py#L427))

- **When:** `isinstance(value, (list, tuple, set))`
- **True/success path:** return [_jsonable(item) for item in value]
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Input-shape branch: normalizes more than one supported representation.

### 31. Line 429 - if/elif in `module._jsonable` ([source](../../src/evaluation/core.py#L429))

- **When:** `isinstance(value, (str, int, float, bool)) or value is None`
- **True/success path:** return value
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Input-shape branch: normalizes more than one supported representation.

## `src/evaluation/runner.py`

Decisions in file: 13.

### 1. Line 41 - if/elif in `module.CachedEvaluationRunner.needs_execution` ([source](../../src/evaluation/runner.py#L41))

- **When:** `refresh`
- **True/success path:** return bool(samples)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 2. Line 56 - conditional expression in `module.CachedEvaluationRunner.run` ([source](../../src/evaluation/runner.py#L56))

- **When:** `refresh`
- **True/success path:** produce {}
- **False/failure path:** produce self.cache.load(namespace, fingerprint)
- **Why it exists:** Cache branch: decides whether stored work can be reused or fresh work is required.

### 3. Line 62 - if/elif in `module.CachedEvaluationRunner.run` ([source](../../src/evaluation/runner.py#L62))

- **When:** `missing`
- **True/success path:** evaluate a nested if decision; set checkpoint = {}; define function store; then 2 more statement(s)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Availability branch: handles a missing file, artifact, record, or optional dependency.

### 4. Line 63 - if/elif in `module.CachedEvaluationRunner.run` ([source](../../src/evaluation/runner.py#L63))

- **When:** `refresh`
- **True/success path:** call self.cache.save(namespace, fingerprint, {})
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Cache branch: decides whether stored work can be reused or fresh work is required.

### 5. Line 70 - if/elif in `module.CachedEvaluationRunner.run.store` ([source](../../src/evaluation/runner.py#L70))

- **When:** `len(checkpoint) >= self.checkpoint_interval`
- **True/success path:** call self.cache.append(namespace, fingerprint, checkpoint); call checkpoint.clear()
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Cache branch: decides whether stored work can be reused or fresh work is required.

### 6. Line 74 - if/elif in `module.CachedEvaluationRunner.run` ([source](../../src/evaluation/runner.py#L74))

- **When:** `self.max_workers == 1`
- **True/success path:** iterate with sample
- **False/failure path:** enter a context-managed operation
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 7. Line 87 - if/elif in `module.CachedEvaluationRunner.run` ([source](../../src/evaluation/runner.py#L87))

- **When:** `checkpoint`
- **True/success path:** call self.cache.append(namespace, fingerprint, checkpoint)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Cache branch: decides whether stored work can be reused or fresh work is required.

### 8. Line 130 - if/elif in `module.retrieval_record_from_output` ([source](../../src/evaluation/runner.py#L130))

- **When:** `hasattr(context, "evidence_paths")`
- **True/success path:** iterate with snippet; iterate with index, path; set capsule_ids = [ candidate.capsule.id for candidate in getattr(context, "selected_capsules", []) ]; then 2 more statement(s)
- **False/failure path:** evaluate a nested if decision
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

### 9. Line 175 - if/elif in `module.retrieval_record_from_output` ([source](../../src/evaluation/runner.py#L175))

- **When:** `hasattr(context, "vector_results")`
- **True/success path:** iterate with result; set neighborhood = context.graph_neighborhood; set nodes = {node.id: node for node in neighborhood.nodes}; then 2 more statement(s)
- **False/failure path:** evaluate a nested if decision
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 10. Line 197 - conditional expression in `module.retrieval_record_from_output` ([source](../../src/evaluation/runner.py#L197))

- **When:** `source`
- **True/success path:** produce source.properties.get("name")
- **False/failure path:** produce edge.source_id
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 11. Line 198 - conditional expression in `module.retrieval_record_from_output` ([source](../../src/evaluation/runner.py#L198))

- **When:** `target`
- **True/success path:** produce target.properties.get("name")
- **False/failure path:** produce edge.target_id
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 12. Line 214 - if/elif in `module.retrieval_record_from_output` ([source](../../src/evaluation/runner.py#L214))

- **When:** `hasattr(context, "results")`
- **True/success path:** iterate with result
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 13. Line 293 - conditional expression in `module._write_csv` ([source](../../src/evaluation/runner.py#L293))

- **When:** `isinstance(value, (list, dict))`
- **True/success path:** produce json.dumps(value, ensure_ascii=False)
- **False/failure path:** produce value
- **Why it exists:** Input-shape branch: normalizes more than one supported representation.

## `src/g_rag/context.py`

Decisions in file: 10.

### 1. Line 24 - conditional expression in `module.ContextBuilder.build.append` ([source](../../src/g_rag/context.py#L24))

- **When:** `lines`
- **True/success path:** produce 1
- **False/failure path:** produce 0
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 2. Line 25 - if/elif in `module.ContextBuilder.build.append` ([source](../../src/g_rag/context.py#L25))

- **When:** `used_chars + addition > self.max_chars`
- **True/success path:** return False
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 3. Line 31 - if/elif in `module.ContextBuilder.build` ([source](../../src/g_rag/context.py#L31))

- **When:** `vector_results`
- **True/success path:** call append("[Ranked source evidence]"); iterate with index, result
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 4. Line 36 - if/elif in `module.ContextBuilder.build` ([source](../../src/g_rag/context.py#L36))

- **When:** `not append( f"{index}. score={result.score:.4f} source={source} {doc.text}" )`
- **True/success path:** stop the current loop
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 5. Line 41 - if/elif in `module.ContextBuilder.build` ([source](../../src/g_rag/context.py#L41))

- **When:** `graph_neighborhood.edges`
- **True/success path:** evaluate a nested if decision; call append("[Ranked graph evidence]"); set nodes = {node.id: node for node in graph_neighborhood.nodes}; then 3 more statement(s)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 6. Line 42 - if/elif in `module.ContextBuilder.build` ([source](../../src/g_rag/context.py#L42))

- **When:** `lines`
- **True/success path:** call append("")
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 7. Line 52 - conditional expression in `module.ContextBuilder.build` ([source](../../src/g_rag/context.py#L52))

- **When:** `source`
- **True/success path:** produce source.properties.get("name")
- **False/failure path:** produce edge.source_id
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 8. Line 55 - conditional expression in `module.ContextBuilder.build` ([source](../../src/g_rag/context.py#L55))

- **When:** `target`
- **True/success path:** produce target.properties.get("name")
- **False/failure path:** produce edge.target_id
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 9. Line 59 - conditional expression in `module.ContextBuilder.build` ([source](../../src/g_rag/context.py#L59))

- **When:** `depth is not None`
- **True/success path:** produce f" depth={depth}"
- **False/failure path:** produce ""
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 10. Line 60 - if/elif in `module.ContextBuilder.build` ([source](../../src/g_rag/context.py#L60))

- **When:** `not append( f"{index}. score={score:.4f}{depth_text} " f"{source_name} -[{edge.type}]-> {target_name}" )`
- **True/success path:** stop the current loop
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

## `src/g_rag/extractors.py`

Decisions in file: 8.

### 1. Line 131 - if/elif in `module.LLMEntityRelationExtractor.extract` ([source](../../src/g_rag/extractors.py#L131))

- **When:** `not source_id or not target_id`
- **True/success path:** skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 2. Line 133 - if/elif in `module.LLMEntityRelationExtractor.extract` ([source](../../src/g_rag/extractors.py#L133))

- **When:** `source_id not in node_ids`
- **True/success path:** call nodes.append(GraphNode(id=source_id, properties={"source_chunk_id": chunk.id})); call node_ids.add(source_id)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 3. Line 136 - if/elif in `module.LLMEntityRelationExtractor.extract` ([source](../../src/g_rag/extractors.py#L136))

- **When:** `target_id not in node_ids`
- **True/success path:** call nodes.append(GraphNode(id=target_id, properties={"source_chunk_id": chunk.id})); call node_ids.add(target_id)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 4. Line 163 - if/elif in `module._ordered_unique` ([source](../../src/g_rag/extractors.py#L163))

- **When:** `not normalized or normalized.lower() in seen`
- **True/success path:** skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 5. Line 177 - if/elif in `module._load_json_object` ([source](../../src/g_rag/extractors.py#L177))

- **When:** `cleaned.startswith("```")`
- **True/success path:** set cleaned = re.sub(r"^```(?:json)?", "", cleaned).strip(); set cleaned = re.sub(r"```$", "", cleaned).strip()
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 6. Line 181 - try/except in `module._load_json_object` ([source](../../src/g_rag/extractors.py#L181))

- **When:** `the protected operation completes without a handled exception`
- **True/success path:** set parsed = json.loads(cleaned)
- **False/failure path:** on json.JSONDecodeError: set start = cleaned.find("{"); set end = cleaned.rfind("}"); evaluate a nested if decision; then 1 more statement(s)
- **Why it exists:** Failure-handling branch: states the recovery, translation, cleanup, or propagation behavior.

### 7. Line 186 - if/elif in `module._load_json_object` ([source](../../src/g_rag/extractors.py#L186))

- **When:** `start < 0 or end < start`
- **True/success path:** raise the active exception
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Validation/fail-fast branch: invalid or incompatible state is rejected explicitly.

### 8. Line 190 - if/elif in `module._load_json_object` ([source](../../src/g_rag/extractors.py#L190))

- **When:** `not isinstance(parsed, dict)`
- **True/success path:** raise ValueError("Extractor response must be a JSON object")
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Validation/fail-fast branch: invalid or incompatible state is rejected explicitly.

## `src/g_rag/pipeline.py`

Decisions in file: 10.

### 1. Line 72 - if/elif in `module.GraphRAG.index_documents` ([source](../../src/g_rag/pipeline.py#L72))

- **When:** `extra_graph_nodes`
- **True/success path:** call self.graph_store.upsert_nodes(extra_graph_nodes); update report.graph_nodes using report.graph_nodes += len(extra_graph_nodes)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 2. Line 75 - if/elif in `module.GraphRAG.index_documents` ([source](../../src/g_rag/pipeline.py#L75))

- **When:** `extra_graph_edges`
- **True/success path:** call self.graph_store.upsert_edges(extra_graph_edges); update report.graph_edges using report.graph_edges += len(extra_graph_edges)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 3. Line 78 - if/elif in `module.GraphRAG.index_documents` ([source](../../src/g_rag/pipeline.py#L78))

- **When:** `not normalized_documents`
- **True/success path:** return report
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 4. Line 95 - if/elif in `module.GraphRAG.index_documents` ([source](../../src/g_rag/pipeline.py#L95))

- **When:** `extract_document_graph`
- **True/success path:** set extraction = self.extractor.extract(chunk); update report.graph_nodes using report.graph_nodes += len(extraction.nodes); update report.graph_edges using report.graph_edges += len(extraction.edges); then 3 more statement(s)
- **False/failure path:** set entity_ids = _native_chunk_entity_ids(chunk)
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 5. Line 129 - if/elif in `module.GraphRAG.index_documents` ([source](../../src/g_rag/pipeline.py#L129))

- **When:** `not missing`
- **True/success path:** skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Availability branch: handles a missing file, artifact, record, or optional dependency.

### 6. Line 137 - if/elif in `module.GraphRAG.index_documents` ([source](../../src/g_rag/pipeline.py#L137))

- **When:** `len(embedding_result.vectors) != len(missing)`
- **True/success path:** raise ValueError( "Embedding adapter returned a different number of vectors " f"({len(embedding_result.vectors)} != {len(missing)})" )
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Validation/fail-fast branch: invalid or incompatible state is rejected explicitly.

### 7. Line 185 - conditional expression in `module.GraphRAG.index_dataset_bundle` ([source](../../src/g_rag/pipeline.py#L185))

- **When:** `include_documents`
- **True/success path:** produce bundle.documents
- **False/failure path:** produce []
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 8. Line 192 - conditional expression in `module.GraphRAG.retrieve` ([source](../../src/g_rag/pipeline.py#L192))

- **When:** `top_k is None`
- **True/success path:** produce self.config.top_k
- **False/failure path:** produce max(0, int(top_k))
- **Why it exists:** Configuration branch: selects behavior requested by runtime settings.

### 9. Line 318 - if/elif in `module._ordered_unique` ([source](../../src/g_rag/pipeline.py#L318))

- **When:** `not value or value in seen`
- **True/success path:** skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 10. Line 331 - if/elif in `module._native_chunk_entity_ids` ([source](../../src/g_rag/pipeline.py#L331))

- **When:** `value`
- **True/success path:** call values.append(_entity_id(str(value)))
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

## `src/g_rag/ranking.py`

Decisions in file: 13.

### 1. Line 108 - if/elif in `module.ProductionEvidenceRanker.rank_graph` ([source](../../src/g_rag/ranking.py#L108))

- **When:** `limit <= 0 or not neighborhood.edges`
- **True/success path:** return RankedGraphEvidence( neighborhood=GraphNeighborhood( seed_ids=neighborhood.seed_ids, nodes=list(neighborhood.nodes), edges=[], ), edge_scores={}, edge_depths={}, )
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Entity-linking branch: changes behavior according to whether an exact graph seed is available.

### 2. Line 163 - if/elif in `module.ProductionEvidenceRanker.rank_graph` ([source](../../src/g_rag/ranking.py#L163))

- **When:** `current is None or (score, edge.id) > (current[1], current[0].id)`
- **True/success path:** set best_by_fact[fact] = (edge, score, depth)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 3. Line 200 - if/elif in `module._select_depth_balanced` ([source](../../src/g_rag/ranking.py#L200))

- **When:** `limit <= 0`
- **True/success path:** return []
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 4. Line 206 - conditional expression in `module._select_depth_balanced` ([source](../../src/g_rag/ranking.py#L206))

- **When:** `depth <= remainder`
- **True/success path:** produce 1
- **False/failure path:** produce 0
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 5. Line 219 - if/elif in `module._select_depth_balanced` ([source](../../src/g_rag/ranking.py#L219))

- **When:** `bucket_position >= len(bucket)`
- **True/success path:** skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 6. Line 222 - if/elif in `module._select_depth_balanced` ([source](../../src/g_rag/ranking.py#L222))

- **When:** `value[0].id not in selected_ids`
- **True/success path:** call selected.append(value); call selected_ids.add(value[0].id); set added = True
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 7. Line 226 - if/elif in `module._select_depth_balanced` ([source](../../src/g_rag/ranking.py#L226))

- **When:** `not added`
- **True/success path:** stop the current loop
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 8. Line 230 - if/elif in `module._select_depth_balanced` ([source](../../src/g_rag/ranking.py#L230))

- **When:** `len(selected) >= limit`
- **True/success path:** stop the current loop
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 9. Line 232 - if/elif in `module._select_depth_balanced` ([source](../../src/g_rag/ranking.py#L232))

- **When:** `value[0].id in selected_ids`
- **True/success path:** skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 10. Line 255 - if/elif in `module._edge_depths` ([source](../../src/g_rag/ranking.py#L255))

- **When:** `depth >= max_depth`
- **True/success path:** skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 11. Line 260 - if/elif in `module._edge_depths` ([source](../../src/g_rag/ranking.py#L260))

- **When:** `previous is None or edge_depth < previous`
- **True/success path:** set result[edge.id] = edge_depth
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 12. Line 262 - if/elif in `module._edge_depths` ([source](../../src/g_rag/ranking.py#L262))

- **When:** `next_id not in node_depth`
- **True/success path:** set node_depth[next_id] = edge_depth; call queue.append(next_id)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 13. Line 297 - if/elif in `module._cosine_overlap` ([source](../../src/g_rag/ranking.py#L297))

- **When:** `not left or not right`
- **True/success path:** return 0.0
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

## `src/helpers/chunking.py`

Decisions in file: 8.

### 1. Line 12 - if/elif in `module.TextChunker.__init__` ([source](../../src/helpers/chunking.py#L12))

- **When:** `chunk_size <= 0`
- **True/success path:** raise ValueError("chunk_size must be greater than zero")
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Validation/fail-fast branch: invalid or incompatible state is rejected explicitly.

### 2. Line 14 - if/elif in `module.TextChunker.__init__` ([source](../../src/helpers/chunking.py#L14))

- **When:** `overlap < 0`
- **True/success path:** raise ValueError("overlap cannot be negative")
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Validation/fail-fast branch: invalid or incompatible state is rejected explicitly.

### 3. Line 16 - if/elif in `module.TextChunker.__init__` ([source](../../src/helpers/chunking.py#L16))

- **When:** `overlap >= chunk_size`
- **True/success path:** raise ValueError("overlap must be smaller than chunk_size")
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Validation/fail-fast branch: invalid or incompatible state is rejected explicitly.

### 4. Line 30 - if/elif in `module.TextChunker.chunk_document` ([source](../../src/helpers/chunking.py#L30))

- **When:** `not text`
- **True/success path:** return []
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 5. Line 38 - if/elif in `module.TextChunker.chunk_document` ([source](../../src/helpers/chunking.py#L38))

- **When:** `end < len(text)`
- **True/success path:** set sentence_boundary = max( text.rfind(".", start, end), text.rfind("?", start, end), text.rfind("!", start, end), text.rfind("\n", start, end), ); evaluate a nested if decision
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 6. Line 45 - if/elif in `module.TextChunker.chunk_document` ([source](../../src/helpers/chunking.py#L45))

- **When:** `sentence_boundary > start + (self.chunk_size // 2)`
- **True/success path:** set end = sentence_boundary + 1
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 7. Line 49 - if/elif in `module.TextChunker.chunk_document` ([source](../../src/helpers/chunking.py#L49))

- **When:** `chunk_text`
- **True/success path:** call chunks.append( Chunk( id=f"{document.id}:chunk:{chunk_index}", document_id=document.id, text=chunk_text, index=chunk_index, metadata=dict(document.metadata), ) ); update chunk_index using chunk_index += 1
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 8. Line 61 - if/elif in `module.TextChunker.chunk_document` ([source](../../src/helpers/chunking.py#L61))

- **When:** `end >= len(text)`
- **True/success path:** stop the current loop
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

## `src/helpers/documents.py`

Decisions in file: 2.

### 1. Line 44 - if/elif in `module._normalize_document` ([source](../../src/helpers/documents.py#L44))

- **When:** `isinstance(document, Document)`
- **True/success path:** return document
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Input-shape branch: normalizes more than one supported representation.

### 2. Line 46 - if/elif in `module._normalize_document` ([source](../../src/helpers/documents.py#L46))

- **When:** `isinstance(document, str)`
- **True/success path:** return Document(id=f"doc:{index}", text=document)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Input-shape branch: normalizes more than one supported representation.

## `src/optimized_grag/graph/algorithms.py`

Decisions in file: 7.

### 1. Line 14 - if/elif in `module.connected_components` ([source](../../src/optimized_grag/graph/algorithms.py#L14))

- **When:** `start_id in seen`
- **True/success path:** skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 2. Line 23 - if/elif in `module.connected_components` ([source](../../src/optimized_grag/graph/algorithms.py#L23))

- **When:** `next_id in allowed and next_id not in seen`
- **True/success path:** call seen.add(next_id); call queue.append(next_id)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 3. Line 34 - conditional expression in `module.largest_component_nodes` ([source](../../src/optimized_grag/graph/algorithms.py#L34))

- **When:** `components`
- **True/success path:** produce components[0]
- **False/failure path:** produce set()
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 4. Line 38 - if/elif in `module.graph_density` ([source](../../src/optimized_grag/graph/algorithms.py#L38))

- **When:** `node_count <= 1`
- **True/success path:** return 0.0
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 5. Line 45 - if/elif in `module.percentile` ([source](../../src/optimized_grag/graph/algorithms.py#L45))

- **When:** `not values`
- **True/success path:** return 0.0
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 6. Line 47 - if/elif in `module.percentile` ([source](../../src/optimized_grag/graph/algorithms.py#L47))

- **When:** `q <= 0`
- **True/success path:** return float(min(values))
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 7. Line 49 - if/elif in `module.percentile` ([source](../../src/optimized_grag/graph/algorithms.py#L49))

- **When:** `q >= 100`
- **True/success path:** return float(max(values))
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

## `src/optimized_grag/graph/local.py`

Decisions in file: 8.

### 1. Line 34 - if/elif in `module.LocalGraph.add_node` ([source](../../src/optimized_grag/graph/local.py#L34))

- **When:** `existing is None`
- **True/success path:** set self.nodes[node.id] = node; return without a value
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 2. Line 48 - if/elif in `module.LocalGraph.add_edge` ([source](../../src/optimized_grag/graph/local.py#L48))

- **When:** `edge.source_id not in self.nodes`
- **True/success path:** call self.add_node(GraphNode(id=edge.source_id))
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 3. Line 50 - if/elif in `module.LocalGraph.add_edge` ([source](../../src/optimized_grag/graph/local.py#L50))

- **When:** `edge.target_id not in self.nodes`
- **True/success path:** call self.add_node(GraphNode(id=edge.target_id))
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 4. Line 54 - if/elif in `module.LocalGraph.add_edge` ([source](../../src/optimized_grag/graph/local.py#L54))

- **When:** `previous is not None`
- **True/success path:** call self.outgoing[previous.source_id].discard(edge.id); call self.incoming[previous.target_id].discard(edge.id); call self._invalidate_neighbors(previous.source_id, previous.target_id)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 5. Line 69 - if/elif in `module.LocalGraph.edge_ids` ([source](../../src/optimized_grag/graph/local.py#L69))

- **When:** `direction == "out"`
- **True/success path:** return set(self.outgoing.get(node_id, set()))
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 6. Line 71 - if/elif in `module.LocalGraph.edge_ids` ([source](../../src/optimized_grag/graph/local.py#L71))

- **When:** `direction == "in"`
- **True/success path:** return set(self.incoming.get(node_id, set()))
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 7. Line 78 - if/elif in `module.LocalGraph.neighbors` ([source](../../src/optimized_grag/graph/local.py#L78))

- **When:** `cached is not None`
- **True/success path:** return list(cached)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Cache branch: decides whether stored work can be reused or fresh work is required.

### 8. Line 83 - conditional expression in `module.LocalGraph.neighbors` ([source](../../src/optimized_grag/graph/local.py#L83))

- **When:** `edge.source_id == node_id`
- **True/success path:** produce edge.target_id
- **False/failure path:** produce edge.source_id
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

## `src/optimized_grag/graph_construction/builder.py`

Decisions in file: 7.

### 1. Line 62 - if/elif in `module.DocumentGraphConstructor.from_documents` ([source](../../src/optimized_grag/graph_construction/builder.py#L62))

- **When:** `self.config.include_chunk_nodes`
- **True/success path:** set chunk_node = _chunk_node(chunk, dataset_name); set chunk_edges = _chunk_edges( chunk=chunk, chunk_node_id=chunk_node.id, entity_nodes=extraction.nodes, previous_chunk_id=previous_chunk_by_document.get(chunk.document_id), ); set previous_chunk_by_document[chunk.document_id] = chunk_node.id; then 2 more statement(s)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Configuration branch: selects behavior requested by runtime settings.

### 2. Line 91 - if/elif in `module.DocumentGraphConstructor.from_documents` ([source](../../src/optimized_grag/graph_construction/builder.py#L91))

- **When:** `self.config.fallback_to_document_chain and len(graph.edges) < self.config.min_extracted_edges`
- **True/success path:** set graph = build_document_chain_graph(normalized_documents, dataset_name=dataset_name); set source = "document_fallback_chain"; set fallback_used = True
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 3. Line 134 - if/elif in `module.DocumentGraphConstructor.from_dataset_bundle` ([source](../../src/optimized_grag/graph_construction/builder.py#L134))

- **When:** `options is not None`
- **True/success path:** set config = GraphConstructionConfig.from_mapping(options)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Configuration branch: selects behavior requested by runtime settings.

### 4. Line 140 - if/elif in `module.DocumentGraphConstructor.from_dataset_bundle` ([source](../../src/optimized_grag/graph_construction/builder.py#L140))

- **When:** `config.use_native_graph and has_native_graph`
- **True/success path:** set nodes = list(getattr(bundle, "graph_nodes", []) or []); set edges = list(getattr(bundle, "graph_edges", []) or []); set graph = LocalGraph.from_nodes_edges(nodes, edges); then 2 more statement(s)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Configuration branch: selects behavior requested by runtime settings.

### 5. Line 161 - if/elif in `module.DocumentGraphConstructor.from_dataset_bundle` ([source](../../src/optimized_grag/graph_construction/builder.py#L161))

- **When:** `config != self.config`
- **True/success path:** set constructor = DocumentGraphConstructor( config=config, extractor=self.extractor, instrumentation=self.instrumentation, )
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Configuration branch: selects behavior requested by runtime settings.

### 6. Line 201 - conditional expression in `module.build_training_graph` ([source](../../src/optimized_grag/graph_construction/builder.py#L201))

- **When:** `result.report`
- **True/success path:** produce result.report.to_dict()
- **False/failure path:** produce {}
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 7. Line 243 - if/elif in `module._chunk_edges` ([source](../../src/optimized_grag/graph_construction/builder.py#L243))

- **When:** `previous_chunk_id`
- **True/success path:** call edges.append( GraphEdge( id=f"{chunk.id}:previous_chunk:{previous_chunk_id}", source_id=previous_chunk_id, target_id=chunk_node_id, type="NEXT_CHUNK", properties={ "source_document_id": chunk.document_id, "source_chunk_id": chunk.id, "ch...
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

## `src/optimized_grag/graph_construction/fallbacks.py`

Decisions in file: 1.

### 1. Line 33 - if/elif in `module.build_document_chain_graph` ([source](../../src/optimized_grag/graph_construction/fallbacks.py#L33))

- **When:** `previous_id is not None`
- **True/success path:** call graph.add_edge( GraphEdge( id=f"document_chain:{previous_id}:{node_id}", source_id=previous_id, target_id=node_id, type="NEXT_DOCUMENT", properties={"dataset": dataset_name}, ) )
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

## `src/optimized_grag/graph_updates/updater.py`

Decisions in file: 10.

### 1. Line 66 - conditional expression in `module.GraphUpdateManager.apply_documents` ([source](../../src/optimized_grag/graph_updates/updater.py#L66))

- **When:** `construction.report`
- **True/success path:** produce construction.report.documents
- **False/failure path:** produce 0
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 2. Line 67 - conditional expression in `module.GraphUpdateManager.apply_documents` ([source](../../src/optimized_grag/graph_updates/updater.py#L67))

- **When:** `construction.report`
- **True/success path:** produce construction.report.chunks
- **False/failure path:** produce len(construction.chunks)
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 3. Line 72 - conditional expression in `module.GraphUpdateManager.apply_documents` ([source](../../src/optimized_grag/graph_updates/updater.py#L72))

- **When:** `construction.report`
- **True/success path:** produce construction.report.to_dict()
- **False/failure path:** produce {}
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 4. Line 79 - if/elif in `module.GraphUpdateManager.apply_documents` ([source](../../src/optimized_grag/graph_updates/updater.py#L79))

- **When:** `config.embed_chunks`
- **True/success path:** set report.vectors = self._upsert_vectors(construction.chunk_graphs)
- **False/failure path:** set report.details['vectors'] = "skipped_by_config"
- **Why it exists:** Configuration branch: selects behavior requested by runtime settings.

### 5. Line 128 - if/elif in `module.GraphUpdateManager._upsert_graph` ([source](../../src/optimized_grag/graph_updates/updater.py#L128))

- **When:** `self.graph_store is not None`
- **True/success path:** call self.graph_store.upsert_nodes(nodes); call self.graph_store.upsert_edges(edges)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 6. Line 139 - if/elif in `module.GraphUpdateManager._upsert_vectors` ([source](../../src/optimized_grag/graph_updates/updater.py#L139))

- **When:** `self.vector_store is None or self.embedding_adapter is None`
- **True/success path:** return 0
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 7. Line 146 - if/elif in `module.GraphUpdateManager._upsert_vectors` ([source](../../src/optimized_grag/graph_updates/updater.py#L146))

- **When:** `not vector_documents`
- **True/success path:** return 0
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 8. Line 171 - if/elif in `module.GraphUpdateManager._maybe_rebuild_capsules` ([source](../../src/optimized_grag/graph_updates/updater.py#L171))

- **When:** `config.rebuild_mode == "skip"`
- **True/success path:** set report.details['capsule_rebuild'] = "skipped_by_config"; return without a value
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

### 9. Line 174 - if/elif in `module.GraphUpdateManager._maybe_rebuild_capsules` ([source](../../src/optimized_grag/graph_updates/updater.py#L174))

- **When:** `self.capsule_pipeline is None`
- **True/success path:** set report.details['capsule_rebuild'] = "skipped_no_capsule_pipeline"; return without a value
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

### 10. Line 194 - if/elif in `module.GraphUpdateManager._maybe_rebuild_capsules` ([source](../../src/optimized_grag/graph_updates/updater.py#L194))

- **When:** `self.capsule_index is None or self.embedding_adapter is None`
- **True/success path:** set report.details['capsule_index'] = "skipped_no_index_or_embeddings"; return without a value
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

## `src/optimized_grag/models/projection_supervision.py`

Decisions in file: 53.

### 1. Line 70 - if/elif in `module.mine_metaqa_path_projection_examples` ([source](../../src/optimized_grag/models/projection_supervision.py#L70))

- **When:** `max_examples is not None and max_examples < 1`
- **True/success path:** raise ValueError("max_examples must be positive or None")
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Validation/fail-fast branch: invalid or incompatible state is rejected explicitly.

### 2. Line 72 - if/elif in `module.mine_metaqa_path_projection_examples` ([source](../../src/optimized_grag/models/projection_supervision.py#L72))

- **When:** `max_positives is not None and max_positives < 1`
- **True/success path:** raise ValueError("max_positives must be positive or None")
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Validation/fail-fast branch: invalid or incompatible state is rejected explicitly.

### 3. Line 74 - if/elif in `module.mine_metaqa_path_projection_examples` ([source](../../src/optimized_grag/models/projection_supervision.py#L74))

- **When:** `max_negatives < 1`
- **True/success path:** raise ValueError("max_negatives must be positive")
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Validation/fail-fast branch: invalid or incompatible state is rejected explicitly.

### 4. Line 119 - if/elif in `module.mine_metaqa_path_projection_examples` ([source](../../src/optimized_grag/models/projection_supervision.py#L119))

- **When:** `not seed_match`
- **True/success path:** update skipped_no_seed using skipped_no_seed += 1; skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Entity-linking branch: changes behavior according to whether an exact graph seed is available.

### 5. Line 136 - if/elif in `module.mine_metaqa_path_projection_examples` ([source](../../src/optimized_grag/models/projection_supervision.py#L136))

- **When:** `not first_edge_ids`
- **True/success path:** update skipped_no_path using skipped_no_path += 1; skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 6. Line 143 - if/elif in `module.mine_metaqa_path_projection_examples` ([source](../../src/optimized_grag/models/projection_supervision.py#L143))

- **When:** `not edge_to_capsules.get(edge_id) and capsule_node_ids_by_id`
- **True/success path:** set (source_id, target_id) = edge_endpoints[edge_id]; set neighbor_id = target_id if source_id == seed_id else source_id; call positive_ids.update( node_to_capsules.get(seed_id, set()) & node_to_capsules.get(neighbor_id, set()) )
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Entity-linking branch: changes behavior according to whether an exact graph seed is available.

### 7. Line 145 - conditional expression in `module.mine_metaqa_path_projection_examples` ([source](../../src/optimized_grag/models/projection_supervision.py#L145))

- **When:** `source_id == seed_id`
- **True/success path:** produce target_id
- **False/failure path:** produce source_id
- **Why it exists:** Entity-linking branch: changes behavior according to whether an exact graph seed is available.

### 8. Line 150 - if/elif in `module.mine_metaqa_path_projection_examples` ([source](../../src/optimized_grag/models/projection_supervision.py#L150))

- **When:** `not positive_ids`
- **True/success path:** update skipped_no_capsule using skipped_no_capsule += 1; skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

### 9. Line 165 - conditional expression in `module.mine_metaqa_path_projection_examples` ([source](../../src/optimized_grag/models/projection_supervision.py#L165))

- **When:** `max_positives is None`
- **True/success path:** produce ranked_positives
- **False/failure path:** produce ranked_positives[:max_positives]
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 10. Line 191 - if/elif in `module.mine_metaqa_path_projection_examples` ([source](../../src/optimized_grag/models/projection_supervision.py#L191))

- **When:** `len(negative_ids) < max_negatives`
- **True/success path:** iterate with capsule_id
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

### 11. Line 193 - if/elif in `module.mine_metaqa_path_projection_examples` ([source](../../src/optimized_grag/models/projection_supervision.py#L193))

- **When:** `capsule_id not in positive_ids and capsule_id not in negative_ids`
- **True/success path:** call negative_ids.append(capsule_id); evaluate a nested if decision
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

### 12. Line 195 - if/elif in `module.mine_metaqa_path_projection_examples` ([source](../../src/optimized_grag/models/projection_supervision.py#L195))

- **When:** `len(negative_ids) >= max_negatives`
- **True/success path:** stop the current loop
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 13. Line 197 - if/elif in `module.mine_metaqa_path_projection_examples` ([source](../../src/optimized_grag/models/projection_supervision.py#L197))

- **When:** `not negative_ids`
- **True/success path:** skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 14. Line 214 - if/elif in `module.mine_metaqa_path_projection_examples` ([source](../../src/optimized_grag/models/projection_supervision.py#L214))

- **When:** `max_examples is not None and len(examples) >= max_examples`
- **True/success path:** stop the current loop
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 15. Line 237 - if/elif in `module.normalized_tokens` ([source](../../src/optimized_grag/models/projection_supervision.py#L237))

- **When:** `not remove_stopwords`
- **True/success path:** return tokens
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 16. Line 262 - if/elif in `module.mine_projection_examples` ([source](../../src/optimized_grag/models/projection_supervision.py#L262))

- **When:** `max_examples is not None and max_examples < 1`
- **True/success path:** raise ValueError("max_examples must be positive or None")
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Validation/fail-fast branch: invalid or incompatible state is rejected explicitly.

### 17. Line 264 - if/elif in `module.mine_projection_examples` ([source](../../src/optimized_grag/models/projection_supervision.py#L264))

- **When:** `max_positives is not None and max_positives < 1`
- **True/success path:** raise ValueError("max_positives must be positive or None")
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Validation/fail-fast branch: invalid or incompatible state is rejected explicitly.

### 18. Line 266 - if/elif in `module.mine_projection_examples` ([source](../../src/optimized_grag/models/projection_supervision.py#L266))

- **When:** `max_negatives < 1`
- **True/success path:** raise ValueError("max_negatives must be positive")
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Validation/fail-fast branch: invalid or incompatible state is rejected explicitly.

### 19. Line 299 - if/elif in `module.mine_projection_examples` ([source](../../src/optimized_grag/models/projection_supervision.py#L299))

- **When:** `not gold_phrases`
- **True/success path:** update skipped_no_gold using skipped_no_gold += 1; skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 20. Line 309 - if/elif in `module.mine_projection_examples` ([source](../../src/optimized_grag/models/projection_supervision.py#L309))

- **When:** `postings and all(postings)`
- **True/success path:** call positive_candidate_ids.update(set.intersection(*postings))
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 21. Line 341 - if/elif in `module.mine_projection_examples` ([source](../../src/optimized_grag/models/projection_supervision.py#L341))

- **When:** `answer_matches or evidence_matches`
- **True/success path:** set score = ( float(answer_matches), float(evidence_matches), float(evidence_overlap), float(question_overlap), -float(len(tokens)), ); call scored_positives.append((score, capsule_id))
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

### 22. Line 351 - if/elif in `module.mine_projection_examples` ([source](../../src/optimized_grag/models/projection_supervision.py#L351))

- **When:** `not scored_positives`
- **True/success path:** update skipped_no_positive using skipped_no_positive += 1; skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 23. Line 358 - conditional expression in `module.mine_projection_examples` ([source](../../src/optimized_grag/models/projection_supervision.py#L358))

- **When:** `max_positives is None`
- **True/success path:** produce all_positive_ids
- **False/failure path:** produce all_positive_ids[:max_positives]
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 24. Line 379 - if/elif in `module.mine_projection_examples` ([source](../../src/optimized_grag/models/projection_supervision.py#L379))

- **When:** `len(negative_ids) < max_negatives`
- **True/success path:** iterate with capsule_id
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

### 25. Line 381 - if/elif in `module.mine_projection_examples` ([source](../../src/optimized_grag/models/projection_supervision.py#L381))

- **When:** `capsule_id not in positive_set and capsule_id not in negative_ids`
- **True/success path:** call negative_ids.append(capsule_id); evaluate a nested if decision
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

### 26. Line 383 - if/elif in `module.mine_projection_examples` ([source](../../src/optimized_grag/models/projection_supervision.py#L383))

- **When:** `len(negative_ids) >= max_negatives`
- **True/success path:** stop the current loop
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 27. Line 385 - if/elif in `module.mine_projection_examples` ([source](../../src/optimized_grag/models/projection_supervision.py#L385))

- **When:** `not negative_ids`
- **True/success path:** skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 28. Line 401 - if/elif in `module.mine_projection_examples` ([source](../../src/optimized_grag/models/projection_supervision.py#L401))

- **When:** `max_examples is not None and len(examples) >= max_examples`
- **True/success path:** stop the current loop
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 29. Line 428 - if/elif in `module.any_positive_ranking_metrics` ([source](../../src/optimized_grag/models/projection_supervision.py#L428))

- **When:** `len(ranks) != len(positive_counts)`
- **True/success path:** raise ValueError("ranks and positive_counts must have equal length")
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Validation/fail-fast branch: invalid or incompatible state is rejected explicitly.

### 30. Line 431 - conditional expression in `module.any_positive_ranking_metrics` ([source](../../src/optimized_grag/models/projection_supervision.py#L431))

- **When:** `isinstance(total_capsules, int)`
- **True/success path:** produce [int(total_capsules)] * len(ranks)
- **False/failure path:** produce [int(value) for value in total_capsules]
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

### 31. Line 435 - if/elif in `module.any_positive_ranking_metrics` ([source](../../src/optimized_grag/models/projection_supervision.py#L435))

- **When:** `len(totals) != len(ranks)`
- **True/success path:** raise ValueError("candidate totals and ranks must have equal length")
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Validation/fail-fast branch: invalid or incompatible state is rejected explicitly.

### 32. Line 437 - if/elif in `module.any_positive_ranking_metrics` ([source](../../src/optimized_grag/models/projection_supervision.py#L437))

- **When:** `any(total < 1 for total in totals)`
- **True/success path:** raise ValueError("total_capsules values must be positive")
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Validation/fail-fast branch: invalid or incompatible state is rejected explicitly.

### 33. Line 439 - if/elif in `module.any_positive_ranking_metrics` ([source](../../src/optimized_grag/models/projection_supervision.py#L439))

- **When:** `not ranks`
- **True/success path:** return {"evaluated_examples": 0, "any_positive_mrr": 0.0}
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 34. Line 454 - conditional expression in `module.any_positive_ranking_metrics` ([source](../../src/optimized_grag/models/projection_supervision.py#L454))

- **When:** `rank <= min(max(int(k), 1), total)`
- **True/success path:** produce 1.0
- **False/failure path:** produce 0.0
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 35. Line 469 - if/elif in `module._evidence_supervision` ([source](../../src/optimized_grag/models/projection_supervision.py#L469))

- **When:** `isinstance(evidence, Mapping)`
- **True/success path:** call phrase_texts.extend( str(evidence.get(key) or "") for key in ("title", "source") ); call fact_texts.append(str(evidence.get("fact") or ""))
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Input-shape branch: normalizes more than one supported representation.

### 36. Line 475 - if/elif in `module._evidence_supervision` ([source](../../src/optimized_grag/models/projection_supervision.py#L475))

- **When:** `isinstance(supporting, Mapping)`
- **True/success path:** call phrase_texts.extend(str(value) for value in supporting.get("title") or [])
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Input-shape branch: normalizes more than one supported representation.

### 37. Line 478 - if/elif in `module._evidence_supervision` ([source](../../src/optimized_grag/models/projection_supervision.py#L478))

- **When:** `isinstance(evidence, (list, tuple)) and evidence`
- **True/success path:** call phrase_texts.append(str(evidence[0])); call fact_texts.append(" ".join(str(part) for part in evidence[1:]))
- **False/failure path:** call fact_texts.append(str(evidence))
- **Why it exists:** Input-shape branch: normalizes more than one supported representation.

### 38. Line 498 - if/elif in `module._gold_first_edge_ids` ([source](../../src/optimized_grag/models/projection_supervision.py#L498))

- **When:** `seed_id not in adjacency or not answer_ids`
- **True/success path:** return result
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Entity-linking branch: changes behavior according to whether an exact graph seed is available.

### 39. Line 501 - if/elif in `module._gold_first_edge_ids` ([source](../../src/optimized_grag/models/projection_supervision.py#L501))

- **When:** `first_node in answer_ids`
- **True/success path:** call result.add(first_edge_id); skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 40. Line 504 - if/elif in `module._gold_first_edge_ids` ([source](../../src/optimized_grag/models/projection_supervision.py#L504))

- **When:** `max_hops < 2`
- **True/success path:** skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 41. Line 508 - if/elif in `module._gold_first_edge_ids` ([source](../../src/optimized_grag/models/projection_supervision.py#L508))

- **When:** `second_node == seed_id`
- **True/success path:** skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Entity-linking branch: changes behavior according to whether an exact graph seed is available.

### 42. Line 510 - if/elif in `module._gold_first_edge_ids` ([source](../../src/optimized_grag/models/projection_supervision.py#L510))

- **When:** `second_node in answer_ids`
- **True/success path:** set found = True; stop the current loop
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 43. Line 513 - if/elif in `module._gold_first_edge_ids` ([source](../../src/optimized_grag/models/projection_supervision.py#L513))

- **When:** `max_hops < 3`
- **True/success path:** skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 44. Line 516 - if/elif in `module._gold_first_edge_ids` ([source](../../src/optimized_grag/models/projection_supervision.py#L516))

- **When:** `third_node in answer_ids`
- **True/success path:** set found = True; stop the current loop
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 45. Line 519 - if/elif in `module._gold_first_edge_ids` ([source](../../src/optimized_grag/models/projection_supervision.py#L519))

- **When:** `found`
- **True/success path:** stop the current loop
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 46. Line 521 - if/elif in `module._gold_first_edge_ids` ([source](../../src/optimized_grag/models/projection_supervision.py#L521))

- **When:** `found`
- **True/success path:** call result.add(first_edge_id)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 47. Line 532 - conditional expression in `module._hop_limit` ([source](../../src/optimized_grag/models/projection_supervision.py#L532))

- **When:** `match`
- **True/success path:** produce int(match.group(1))
- **False/failure path:** produce 3
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 48. Line 545 - if/elif in `module._deduplicate_phrases` ([source](../../src/optimized_grag/models/projection_supervision.py#L545))

- **When:** `phrase and phrase not in seen`
- **True/success path:** call result.append(phrase); call seen.add(phrase)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 49. Line 556 - if/elif in `module._rotated_ids` ([source](../../src/optimized_grag/models/projection_supervision.py#L556))

- **When:** `not values`
- **True/success path:** return ()
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 50. Line 564 - if/elif in `module._random_recall` ([source](../../src/optimized_grag/models/projection_supervision.py#L564))

- **When:** `positives == 0 or k == 0`
- **True/success path:** return 0.0
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 51. Line 566 - if/elif in `module._random_recall` ([source](../../src/optimized_grag/models/projection_supervision.py#L566))

- **When:** `k >= total - positives + 1`
- **True/success path:** return 1.0
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 52. Line 576 - if/elif in `module._random_best_rank_mrr` ([source](../../src/optimized_grag/models/projection_supervision.py#L576))

- **When:** `positives == 0`
- **True/success path:** return 0.0
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 53. Line 587 - conditional expression in `module._mean` ([source](../../src/optimized_grag/models/projection_supervision.py#L587))

- **When:** `values`
- **True/success path:** produce float(sum(values) / len(values))
- **False/failure path:** produce 0.0
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

## `src/optimized_grag/models/rgcn.py`

Decisions in file: 2.

### 1. Line 20 - if/elif in `module.RGCNLayer.__init__` ([source](../../src/optimized_grag/models/rgcn.py#L20))

- **When:** `message_batch_size < 1`
- **True/success path:** raise ValueError("message_batch_size must be at least 1")
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Validation/fail-fast branch: invalid or incompatible state is rejected explicitly.

### 2. Line 91 - if/elif in `module.split_edges` ([source](../../src/optimized_grag/models/rgcn.py#L91))

- **When:** `val_size >= len(shuffled)`
- **True/success path:** set val_size = 1
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

## `src/optimized_grag/models/structural.py`

Decisions in file: 35.

### 1. Line 25 - if/elif in `module.FoldedQueryProjector.project` ([source](../../src/optimized_grag/models/structural.py#L25))

- **When:** `not query_vector`
- **True/success path:** return [0.0] * self.dimension
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 2. Line 52 - if/elif in `module.FeatureStructuralEncoder.encode_capsule` ([source](../../src/optimized_grag/models/structural.py#L52))

- **When:** `len(raw) < self.dimension`
- **True/success path:** call raw.extend([0.0] * (self.dimension - len(raw)))
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 3. Line 94 - conditional expression in `module.TrainedStructuralEncoder.__init__` ([source](../../src/optimized_grag/models/structural.py#L94))

- **When:** `self.routing_vectors`
- **True/success path:** produce "semantic_capsule_text"
- **False/failure path:** produce "structural_rgcn"
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

### 4. Line 116 - conditional expression in `module.TrainedStructuralEncoder.bind_capsules` ([source](../../src/optimized_grag/models/structural.py#L116))

- **When:** `self.routing_vectors`
- **True/success path:** produce sum(capsule_id in self.routing_vectors for capsule_id in ids)
- **False/failure path:** produce matches
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

### 5. Line 120 - conditional expression in `module.TrainedStructuralEncoder.bind_capsules` ([source](../../src/optimized_grag/models/structural.py#L120))

- **When:** `ids`
- **True/success path:** produce matches / len(ids)
- **False/failure path:** produce 0.0
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 6. Line 136 - conditional expression in `module.TrainedStructuralEncoder.encode_capsule` ([source](../../src/optimized_grag/models/structural.py#L136))

- **When:** `self.trained_space_enabled`
- **True/success path:** produce self.capsule_vectors.get(capsule.id)
- **False/failure path:** produce None
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

### 7. Line 137 - if/elif in `module.TrainedStructuralEncoder.encode_capsule` ([source](../../src/optimized_grag/models/structural.py#L137))

- **When:** `vector is not None`
- **True/success path:** return vector
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 8. Line 149 - if/elif in `module.TrainedStructuralEncoder.encode_routing_capsule` ([source](../../src/optimized_grag/models/structural.py#L149))

- **When:** `self.trained_space_enabled and self.routing_vectors`
- **True/success path:** set vector = self.routing_vectors.get(capsule.id); evaluate a nested if decision
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

### 9. Line 151 - if/elif in `module.TrainedStructuralEncoder.encode_routing_capsule` ([source](../../src/optimized_grag/models/structural.py#L151))

- **When:** `vector is not None`
- **True/success path:** return vector
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 10. Line 156 - if/elif in `module.TrainedStructuralEncoder.project_query` ([source](../../src/optimized_grag/models/structural.py#L156))

- **When:** `not self.trained_space_enabled`
- **True/success path:** set projected = self.fallback.project_query(query_vector); return _resize_and_normalize(projected, self.routing_output_dim)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Configuration branch: selects behavior requested by runtime settings.

### 11. Line 159 - if/elif in `module.TrainedStructuralEncoder.project_query` ([source](../../src/optimized_grag/models/structural.py#L159))

- **When:** `self.projector is None`
- **True/success path:** set projected = self.fallback.project_query(query_vector); return _resize_and_normalize(projected, self.routing_output_dim)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 12. Line 162 - try/except in `module.TrainedStructuralEncoder.project_query` ([source](../../src/optimized_grag/models/structural.py#L162))

- **When:** `the protected operation completes without a handled exception`
- **True/success path:** import torch
- **False/failure path:** on ImportError: set projected = self.fallback.project_query(query_vector); return _resize_and_normalize(projected, self.routing_output_dim)
- **Why it exists:** Failure-handling branch: states the recovery, translation, cleanup, or propagation behavior.

### 13. Line 170 - if/elif in `module.TrainedStructuralEncoder.project_query` ([source](../../src/optimized_grag/models/structural.py#L170))

- **When:** `len(values) < input_dim`
- **True/success path:** call values.extend([0.0] * (input_dim - len(values)))
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 14. Line 179 - if/elif in `module.TrainedStructuralEncoder.project_structural_query` ([source](../../src/optimized_grag/models/structural.py#L179))

- **When:** `self.routing_vectors`
- **True/success path:** return []
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 15. Line 187 - conditional expression in `module.TrainedStructuralEncoder._load_capsule_vectors` ([source](../../src/optimized_grag/models/structural.py#L187))

- **When:** `manifest`
- **True/success path:** produce manifest.split(":", 1)[0]
- **False/failure path:** produce "capsule_rgcn_embeddings.npz"
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

### 16. Line 189 - if/elif in `module.TrainedStructuralEncoder._load_capsule_vectors` ([source](../../src/optimized_grag/models/structural.py#L189))

- **When:** `not path.exists()`
- **True/success path:** return {}
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Availability branch: handles a missing file, artifact, record, or optional dependency.

### 17. Line 191 - try/except in `module.TrainedStructuralEncoder._load_capsule_vectors` ([source](../../src/optimized_grag/models/structural.py#L191))

- **When:** `the protected operation completes without a handled exception`
- **True/success path:** import numpy as np
- **False/failure path:** on ImportError: return {}
- **Why it exists:** Failure-handling branch: states the recovery, translation, cleanup, or propagation behavior.

### 18. Line 206 - if/elif in `module.TrainedStructuralEncoder._load_projector` ([source](../../src/optimized_grag/models/structural.py#L206))

- **When:** `not metadata_path.exists() or not weights_path.exists()`
- **True/success path:** return None
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Availability branch: handles a missing file, artifact, record, or optional dependency.

### 19. Line 208 - try/except in `module.TrainedStructuralEncoder._load_projector` ([source](../../src/optimized_grag/models/structural.py#L208))

- **When:** `the protected operation completes without a handled exception`
- **True/success path:** import torch; import torch.nn as nn; import torch.nn.functional as F
- **False/failure path:** on ImportError: return None
- **Why it exists:** Failure-handling branch: states the recovery, translation, cleanup, or propagation behavior.

### 20. Line 219 - if/elif in `module.TrainedStructuralEncoder._load_projector` ([source](../../src/optimized_grag/models/structural.py#L219))

- **When:** `input_dim <= 0 or output_dim <= 0`
- **True/success path:** return None
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 21. Line 225 - if/elif in `module.TrainedStructuralEncoder._load_projector.ProjectionMLP.__init__` ([source](../../src/optimized_grag/models/structural.py#L225))

- **When:** `architecture == "identity_residual_mlp"`
- **True/success path:** set self.base = nn.Identity() if input_dim == output_dim else nn.Linear(input_dim, output_dim, bias=False); set self.residual = nn.Sequential( nn.Linear(input_dim, hidden_dim), nn.LayerNorm(hidden_dim), nn.GELU(), nn.Dropout(dropout), nn.Linear(hidden_dim, output_dim), )
- **False/failure path:** set self.net = nn.Sequential( nn.Linear(input_dim, hidden_dim), nn.LayerNorm(hidden_dim), nn.GELU(), nn.Dropout(dropout), nn.Linear(hidden_dim, output_dim), )
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 22. Line 227 - conditional expression in `module.TrainedStructuralEncoder._load_projector.ProjectionMLP.__init__` ([source](../../src/optimized_grag/models/structural.py#L227))

- **When:** `input_dim == output_dim`
- **True/success path:** produce nn.Identity()
- **False/failure path:** produce nn.Linear(input_dim, output_dim, bias=False)
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 23. Line 248 - if/elif in `module.TrainedStructuralEncoder._load_projector.ProjectionMLP.forward` ([source](../../src/optimized_grag/models/structural.py#L248))

- **When:** `architecture == "identity_residual_mlp"`
- **True/success path:** return F.normalize(self.base(x) + self.residual(x), dim=-1)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 24. Line 261 - if/elif in `module.TrainedStructuralEncoder._load_routing_vectors` ([source](../../src/optimized_grag/models/structural.py#L261))

- **When:** `not metadata_path.exists()`
- **True/success path:** return {}
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Availability branch: handles a missing file, artifact, record, or optional dependency.

### 25. Line 263 - try/except in `module.TrainedStructuralEncoder._load_routing_vectors` ([source](../../src/optimized_grag/models/structural.py#L263))

- **When:** `the protected operation completes without a handled exception`
- **True/success path:** set metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
- **False/failure path:** on (OSError, json.JSONDecodeError): return {}
- **Why it exists:** Failure-handling branch: states the recovery, translation, cleanup, or propagation behavior.

### 26. Line 267 - if/elif in `module.TrainedStructuralEncoder._load_routing_vectors` ([source](../../src/optimized_grag/models/structural.py#L267))

- **When:** `str(metadata.get("target_space") or "") != "semantic_capsule_text"`
- **True/success path:** return {}
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

### 27. Line 271 - if/elif in `module.TrainedStructuralEncoder._load_routing_vectors` ([source](../../src/optimized_grag/models/structural.py#L271))

- **When:** `not manifest or not path.exists()`
- **True/success path:** return {}
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Availability branch: handles a missing file, artifact, record, or optional dependency.

### 28. Line 273 - try/except in `module.TrainedStructuralEncoder._load_routing_vectors` ([source](../../src/optimized_grag/models/structural.py#L273))

- **When:** `the protected operation completes without a handled exception`
- **True/success path:** import numpy as np
- **False/failure path:** on ImportError: return {}
- **Why it exists:** Failure-handling branch: states the recovery, translation, cleanup, or propagation behavior.

### 29. Line 293 - if/elif in `module.TrainedStructuralEncoder._metadata_value` ([source](../../src/optimized_grag/models/structural.py#L293))

- **When:** `not path.exists()`
- **True/success path:** return None
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Availability branch: handles a missing file, artifact, record, or optional dependency.

### 30. Line 295 - try/except in `module.TrainedStructuralEncoder._metadata_value` ([source](../../src/optimized_grag/models/structural.py#L295))

- **When:** `the protected operation completes without a handled exception`
- **True/success path:** set metadata = json.loads(path.read_text(encoding="utf-8"))
- **False/failure path:** on (OSError, json.JSONDecodeError): return None
- **Why it exists:** Failure-handling branch: states the recovery, translation, cleanup, or propagation behavior.

### 31. Line 300 - conditional expression in `module.TrainedStructuralEncoder._metadata_value` ([source](../../src/optimized_grag/models/structural.py#L300))

- **When:** `value`
- **True/success path:** produce str(value)
- **False/failure path:** produce None
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 32. Line 304 - if/elif in `module.cosine_similarity` ([source](../../src/optimized_grag/models/structural.py#L304))

- **When:** `not left or not right`
- **True/success path:** return 0.0
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 33. Line 310 - if/elif in `module.cosine_similarity` ([source](../../src/optimized_grag/models/structural.py#L310))

- **When:** `left_norm == 0.0 or right_norm == 0.0`
- **True/success path:** return 0.0
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 34. Line 331 - if/elif in `module._l2_normalize` ([source](../../src/optimized_grag/models/structural.py#L331))

- **When:** `norm == 0.0`
- **True/success path:** return values
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 35. Line 343 - if/elif in `module._resize_and_normalize` ([source](../../src/optimized_grag/models/structural.py#L343))

- **When:** `len(values) < dimension`
- **True/success path:** set values = [*values, *([0.0] * (dimension - len(values)))]
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

## `src/optimized_grag/partitioning/anchors.py`

Decisions in file: 4.

### 1. Line 22 - if/elif in `module.AnchorSelector.select` ([source](../../src/optimized_grag/partitioning/anchors.py#L22))

- **When:** `hubs.is_hub(node_id) and len(region.node_ids) > self.config.anchors_per_region`
- **True/success path:** skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 2. Line 30 - if/elif in `module.AnchorSelector.select` ([source](../../src/optimized_grag/partitioning/anchors.py#L30))

- **When:** `not scored`
- **True/success path:** set scored = [(graph.degree(node_id), node_id) for node_id in region.node_ids]
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 3. Line 38 - if/elif in `module._document_frequency` ([source](../../src/optimized_grag/partitioning/anchors.py#L38))

- **When:** `"source_document_id" in properties or "document_id" in properties`
- **True/success path:** return 1.0
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 4. Line 40 - if/elif in `module._document_frequency` ([source](../../src/optimized_grag/partitioning/anchors.py#L40))

- **When:** `"source_chunk_id" in properties`
- **True/success path:** return 0.5
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

## `src/optimized_grag/partitioning/capsule_builder.py`

Decisions in file: 15.

### 1. Line 35 - if/elif in `module.CapsuleBuilder.build_for_region` ([source](../../src/optimized_grag/partitioning/capsule_builder.py#L35))

- **When:** `capsule is not None`
- **True/success path:** call capsules.append(capsule)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

### 2. Line 46 - if/elif in `module.CapsuleBuilder.build` ([source](../../src/optimized_grag/partitioning/capsule_builder.py#L46))

- **When:** `anchor_id not in graph.nodes`
- **True/success path:** return None
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 3. Line 56 - if/elif in `module.CapsuleBuilder.build` ([source](../../src/optimized_grag/partitioning/capsule_builder.py#L56))

- **When:** `depth >= self.config.max_hops`
- **True/success path:** skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 4. Line 60 - if/elif in `module.CapsuleBuilder.build` ([source](../../src/optimized_grag/partitioning/capsule_builder.py#L60))

- **When:** `hubs.is_hub(node_id)`
- **True/success path:** set neighbors = neighbors[: self.config.max_hub_neighbors]
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 5. Line 64 - if/elif in `module.CapsuleBuilder.build` ([source](../../src/optimized_grag/partitioning/capsule_builder.py#L64))

- **When:** `len(node_ids) >= self.config.max_capsule_nodes`
- **True/success path:** stop the current loop
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

### 6. Line 67 - if/elif in `module.CapsuleBuilder.build` ([source](../../src/optimized_grag/partitioning/capsule_builder.py#L67))

- **When:** `len(edge_ids) >= self.config.max_capsule_edges`
- **True/success path:** stop the current loop
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

### 7. Line 69 - if/elif in `module.CapsuleBuilder.build` ([source](../../src/optimized_grag/partitioning/capsule_builder.py#L69))

- **When:** `next_id not in node_ids`
- **True/success path:** call node_ids.add(next_id); evaluate a nested if decision
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 8. Line 71 - if/elif in `module.CapsuleBuilder.build` ([source](../../src/optimized_grag/partitioning/capsule_builder.py#L71))

- **When:** `next_id not in seen_depth or seen_depth[next_id] > depth + 1`
- **True/success path:** set seen_depth[next_id] = depth + 1; call queue.append((next_id, depth + 1))
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 9. Line 83 - if/elif in `module.CapsuleBuilder.build` ([source](../../src/optimized_grag/partitioning/capsule_builder.py#L83))

- **When:** `edge.source_id in node_ids and edge.target_id in node_ids`
- **True/success path:** call edge_ids.add(edge_id)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 10. Line 85 - if/elif in `module.CapsuleBuilder.build` ([source](../../src/optimized_grag/partitioning/capsule_builder.py#L85))

- **When:** `len(edge_ids) > self.config.max_capsule_edges`
- **True/success path:** set edge_ids = set(sorted(edge_ids)[: self.config.max_capsule_edges])
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

### 11. Line 90 - if/elif in `module.CapsuleBuilder.build` ([source](../../src/optimized_grag/partitioning/capsule_builder.py#L90))

- **When:** `not nodes`
- **True/success path:** return None
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 12. Line 115 - if/elif in `module.CapsuleBuilder._ranked_neighbors` ([source](../../src/optimized_grag/partitioning/capsule_builder.py#L115))

- **When:** `next_id not in region_nodes`
- **True/success path:** skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 13. Line 120 - conditional expression in `module.CapsuleBuilder._ranked_neighbors` ([source](../../src/optimized_grag/partitioning/capsule_builder.py#L120))

- **When:** `hubs.is_hub(next_id)`
- **True/success path:** produce 0.25
- **False/failure path:** produce 1.0
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 14. Line 137 - if/elif in `module.CapsuleBuilder._boundary_overlap` ([source](../../src/optimized_grag/partitioning/capsule_builder.py#L137))

- **When:** `next_id in node_ids or next_id not in region_nodes`
- **True/success path:** skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 15. Line 140 - if/elif in `module.CapsuleBuilder._boundary_overlap` ([source](../../src/optimized_grag/partitioning/capsule_builder.py#L140))

- **When:** `hubs.is_hub(next_id)`
- **True/success path:** update score using score *= 0.5
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

## `src/optimized_grag/partitioning/pipeline.py`

Decisions in file: 10.

### 1. Line 70 - if/elif in `module.CapsuleConstructionPipeline.build` ([source](../../src/optimized_grag/partitioning/pipeline.py#L70))

- **When:** `repaired is not None`
- **True/success path:** call capsules.append(repaired)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

### 2. Line 75 - if/elif in `module.CapsuleConstructionPipeline.build` ([source](../../src/optimized_grag/partitioning/pipeline.py#L75))

- **When:** `self.config.ensure_node_coverage`
- **True/success path:** enter a context-managed operation
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Configuration branch: selects behavior requested by runtime settings.

### 3. Line 87 - conditional expression in `module.CapsuleConstructionPipeline.build` ([source](../../src/optimized_grag/partitioning/pipeline.py#L87))

- **When:** `capsules`
- **True/success path:** produce set().union(*(capsule.node_ids for capsule in capsules))
- **False/failure path:** produce set()
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

### 4. Line 89 - if/elif in `module.CapsuleConstructionPipeline.build` ([source](../../src/optimized_grag/partitioning/pipeline.py#L89))

- **When:** `uncovered_node_ids`
- **True/success path:** raise RuntimeError( "Capsule coverage invariant failed for " f"{len(uncovered_node_ids)} graph nodes; examples={sorted(uncovered_node_ids)[:5]}" )
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Validation/fail-fast branch: invalid or incompatible state is rejected explicitly.

### 5. Line 118 - conditional expression in `module.CapsuleConstructionPipeline.build` ([source](../../src/optimized_grag/partitioning/pipeline.py#L118))

- **When:** `graph.nodes`
- **True/success path:** produce len(covered_node_ids) / len(graph.nodes)
- **False/failure path:** produce 1.0
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 6. Line 133 - conditional expression in `module.CapsuleConstructionPipeline._ensure_node_coverage` ([source](../../src/optimized_grag/partitioning/pipeline.py#L133))

- **When:** `capsules`
- **True/success path:** produce set().union(*(capsule.node_ids for capsule in capsules))
- **False/failure path:** produce set()
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

### 7. Line 139 - if/elif in `module.CapsuleConstructionPipeline._ensure_node_coverage` ([source](../../src/optimized_grag/partitioning/pipeline.py#L139))

- **When:** `node_id in covered`
- **True/success path:** skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 8. Line 142 - if/elif in `module.CapsuleConstructionPipeline._ensure_node_coverage` ([source](../../src/optimized_grag/partitioning/pipeline.py#L142))

- **When:** `capsule is None`
- **True/success path:** skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

### 9. Line 145 - if/elif in `module.CapsuleConstructionPipeline._ensure_node_coverage` ([source](../../src/optimized_grag/partitioning/pipeline.py#L145))

- **When:** `repaired is None`
- **True/success path:** skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 10. Line 163 - if/elif in `module._deduplicate_capsules` ([source](../../src/optimized_grag/partitioning/pipeline.py#L163))

- **When:** `signature in signatures`
- **True/success path:** skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

## `src/optimized_grag/partitioning/regions.py`

Decisions in file: 6.

### 1. Line 32 - if/elif in `module.RegionPartitioner._recursive_split` ([source](../../src/optimized_grag/partitioning/regions.py#L32))

- **When:** `len(region.node_ids) <= self.config.max_region_nodes`
- **True/success path:** return [region]
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 2. Line 36 - if/elif in `module.RegionPartitioner._recursive_split` ([source](../../src/optimized_grag/partitioning/regions.py#L36))

- **When:** `not self._split_is_good(groups, len(region.node_ids))`
- **True/success path:** set groups = self._balanced_split(graph, region.node_ids)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 3. Line 61 - if/elif in `module.RegionPartitioner._label_propagation_split` ([source](../../src/optimized_grag/partitioning/regions.py#L61))

- **When:** `not neighbor_labels`
- **True/success path:** skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 4. Line 67 - if/elif in `module.RegionPartitioner._label_propagation_split` ([source](../../src/optimized_grag/partitioning/regions.py#L67))

- **When:** `labels[node_id] != best_label`
- **True/success path:** set labels[node_id] = best_label; set changed = True
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 5. Line 70 - if/elif in `module.RegionPartitioner._label_propagation_split` ([source](../../src/optimized_grag/partitioning/regions.py#L70))

- **When:** `not changed`
- **True/success path:** stop the current loop
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 6. Line 79 - if/elif in `module.RegionPartitioner._split_is_good` ([source](../../src/optimized_grag/partitioning/regions.py#L79))

- **When:** `len(groups) <= 1`
- **True/success path:** return False
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

## `src/optimized_grag/partitioning/types.py`

Decisions in file: 6.

### 1. Line 45 - if/elif in `module.GraphCapsule.__post_init__` ([source](../../src/optimized_grag/partitioning/types.py#L45))

- **When:** `not self.relation_types`
- **True/success path:** set self.relation_types = {edge.type for edge in self.edges}
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 2. Line 47 - if/elif in `module.GraphCapsule.__post_init__` ([source](../../src/optimized_grag/partitioning/types.py#L47))

- **When:** `not self.source_document_ids`
- **True/success path:** set source_ids = set(); iterate with edge; iterate with node; then 1 more statement(s)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 3. Line 51 - if/elif in `module.GraphCapsule.__post_init__` ([source](../../src/optimized_grag/partitioning/types.py#L51))

- **When:** `source_id`
- **True/success path:** call source_ids.add(str(source_id))
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 4. Line 55 - if/elif in `module.GraphCapsule.__post_init__` ([source](../../src/optimized_grag/partitioning/types.py#L55))

- **When:** `source_id`
- **True/success path:** call source_ids.add(str(source_id))
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 5. Line 58 - if/elif in `module.GraphCapsule.__post_init__` ([source](../../src/optimized_grag/partitioning/types.py#L58))

- **When:** `not self.summary`
- **True/success path:** set self.summary = capsule_summary(self)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

### 6. Line 90 - if/elif in `module.capsule_summary` ([source](../../src/optimized_grag/partitioning/types.py#L90))

- **When:** `routing_snippets`
- **True/success path:** update summary using summary += " Representative source text: " + " | ".join(routing_snippets)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

## `src/optimized_grag/partitioning/validation.py`

Decisions in file: 9.

### 1. Line 27 - if/elif in `module.CapsuleValidator.repair` ([source](../../src/optimized_grag/partitioning/validation.py#L27))

- **When:** `len(node_ids) > self.config.max_capsule_nodes`
- **True/success path:** set ordered = sorted(node_ids, key=lambda node_id: (-graph.degree(node_id), node_id)); set keep = set(ordered[: self.config.max_capsule_nodes]); evaluate a nested if decision; then 1 more statement(s)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

### 2. Line 30 - if/elif in `module.CapsuleValidator.repair` ([source](../../src/optimized_grag/partitioning/validation.py#L30))

- **When:** `capsule.anchor_id in node_ids`
- **True/success path:** call keep.add(capsule.anchor_id)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

### 3. Line 41 - if/elif in `module.CapsuleValidator.repair` ([source](../../src/optimized_grag/partitioning/validation.py#L41))

- **When:** `len(edge_ids) > self.config.max_capsule_edges`
- **True/success path:** set edge_ids = set(sorted(edge_ids)[: self.config.max_capsule_edges])
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

### 4. Line 46 - if/elif in `module.CapsuleValidator.repair` ([source](../../src/optimized_grag/partitioning/validation.py#L46))

- **When:** `largest and connected_ratio < self.config.min_connected_ratio`
- **True/success path:** set node_ids = largest; set edge_ids = { edge_id for edge_id in edge_ids if graph.edges[edge_id].source_id in node_ids and graph.edges[edge_id].target_id in node_ids }
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 5. Line 54 - if/elif in `module.CapsuleValidator.repair` ([source](../../src/optimized_grag/partitioning/validation.py#L54))

- **When:** `not node_ids`
- **True/success path:** return None
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 6. Line 67 - if/elif in `module.CapsuleValidator.repair` ([source](../../src/optimized_grag/partitioning/validation.py#L67))

- **When:** `stats.hub_count / max(stats.node_count, 1) > self.config.max_hub_ratio`
- **True/success path:** set non_hubs = {node_id for node_id in node_ids if not hubs.is_hub(node_id)}; evaluate a nested if decision
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 7. Line 69 - if/elif in `module.CapsuleValidator.repair` ([source](../../src/optimized_grag/partitioning/validation.py#L69))

- **When:** `non_hubs`
- **True/success path:** set node_ids = non_hubs | ({capsule.anchor_id} if capsule.anchor_id in node_ids else set())
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

### 8. Line 70 - conditional expression in `module.CapsuleValidator.repair` ([source](../../src/optimized_grag/partitioning/validation.py#L70))

- **When:** `capsule.anchor_id in node_ids`
- **True/success path:** produce {capsule.anchor_id}
- **False/failure path:** produce set()
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

### 9. Line 74 - if/elif in `module.CapsuleValidator.repair` ([source](../../src/optimized_grag/partitioning/validation.py#L74))

- **When:** `not nodes`
- **True/success path:** return None
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

## `src/optimized_grag/pipeline.py`

Decisions in file: 10.

### 1. Line 133 - if/elif in `module.OptimizedGraphRAG.index_documents` ([source](../../src/optimized_grag/pipeline.py#L133))

- **When:** `extra_graph_nodes`
- **True/success path:** call self._add_graph_nodes(extra_graph_nodes); update report.graph_nodes using report.graph_nodes += len(extra_graph_nodes)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 2. Line 136 - if/elif in `module.OptimizedGraphRAG.index_documents` ([source](../../src/optimized_grag/pipeline.py#L136))

- **When:** `extra_graph_edges`
- **True/success path:** call self._add_graph_edges(extra_graph_edges); update report.graph_edges using report.graph_edges += len(extra_graph_edges)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 3. Line 140 - if/elif in `module.OptimizedGraphRAG.index_documents` ([source](../../src/optimized_grag/pipeline.py#L140))

- **When:** `normalized_documents`
- **True/success path:** set construction = self.graph_constructor.from_documents(normalized_documents); evaluate a nested if decision; set vector_documents = []; then 6 more statement(s)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 4. Line 142 - if/elif in `module.OptimizedGraphRAG.index_documents` ([source](../../src/optimized_grag/pipeline.py#L142))

- **When:** `construction.report is not None`
- **True/success path:** set report.chunks = construction.report.chunks; set report.details['graph_construction'] = construction.report.to_dict()
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 5. Line 156 - if/elif in `module.OptimizedGraphRAG.index_documents` ([source](../../src/optimized_grag/pipeline.py#L156))

- **When:** `vector_documents`
- **True/success path:** enter a context-managed operation; iterate with document, vector; enter a context-managed operation; then 1 more statement(s)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 6. Line 184 - conditional expression in `module.OptimizedGraphRAG.index_dataset_bundle` ([source](../../src/optimized_grag/pipeline.py#L184))

- **When:** `include_documents`
- **True/success path:** produce bundle.documents
- **False/failure path:** produce []
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 7. Line 219 - if/elif in `module.OptimizedGraphRAG.rebuild_capsules` ([source](../../src/optimized_grag/pipeline.py#L219))

- **When:** `callable(bind_capsules)`
- **True/success path:** set artifact_match_rate = bind_capsules(result.capsules)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

### 8. Line 232 - if/elif in `module.OptimizedGraphRAG.rebuild_capsules` ([source](../../src/optimized_grag/pipeline.py#L232))

- **When:** `report is not None`
- **True/success path:** set report.capsules = len(result.capsules); set report.capsule_edges = sum(len(neighbors) for neighbors in result.supergraph.adjacency.values()) // 2; set report.details['capsule_build'] = result.metadata; then 2 more statement(s)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

### 9. Line 242 - if/elif in `module.OptimizedGraphRAG.rebuild_capsules` ([source](../../src/optimized_grag/pipeline.py#L242))

- **When:** `artifact_match_rate is not None`
- **True/success path:** set report.details['trained_capsule_match_rate'] = artifact_match_rate; set report.details['trained_structural_space_enabled'] = bool( getattr(self.structural_encoder, "trained_space_enabled", False) ); set report.details['runtime_capsule_fingerprint'] = getattr( self.structural_encoder, "runtime_fingerprint", None ); then 1 more statement(s)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

### 10. Line 265 - if/elif in `module.OptimizedGraphRAG.retrieve` ([source](../../src/optimized_grag/pipeline.py#L265))

- **When:** `self.config.exact_seed_capsule_routing and seed_node_ids`
- **True/success path:** set selected_capsules = self.capsule_index.exact_seed_candidates( seed_node_ids=seed_node_ids, limit=self.config.top_k_capsules, ); set capsule_route_mode = "exact_seed_inverted_index"
- **False/failure path:** set selected_capsules = self.router.route( query=question, query_vector=query_vector, query_entities=[str(entity) for entity in query_entities], seed_node_ids=seed_node_ids, first_stage_limit=self.config.first_stage_candidate_capsules, top_k=self.config.top_k_c...; set capsule_route_mode = "learned_projection_fallback"
- **Why it exists:** Entity-linking branch: changes behavior according to whether an exact graph seed is available.

## `src/optimized_grag/retrieval/capsule_index.py`

Decisions in file: 59.

### 1. Line 56 - conditional expression in `module.CapsuleIndex.build` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L56))

- **When:** `callable(encode_routing_capsule)`
- **True/success path:** produce [encode_routing_capsule(capsule) for capsule in capsules]
- **False/failure path:** produce structural_vectors
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

### 2. Line 67 - if/elif in `module.CapsuleIndex.build` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L67))

- **When:** `use_trained_space`
- **True/success path:** set vectors = routing_vectors; set routing_kind = str( getattr(self.structural_encoder, "routing_space_kind", "structural_rgcn") ); set self.retrieval_mode = "trained_semantic_projection" if routing_kind == "semantic_capsule_text" else "trained_structural"
- **False/failure path:** set summaries = [capsule.summary for capsule in capsules]; set vectors = embedding_adapter.embed_texts(summaries).vectors if summaries else []; set self.retrieval_mode = "semantic_text"
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

### 3. Line 73 - conditional expression in `module.CapsuleIndex.build` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L73))

- **When:** `routing_kind == "semantic_capsule_text"`
- **True/success path:** produce "trained_semantic_projection"
- **False/failure path:** produce "trained_structural"
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

### 4. Line 79 - conditional expression in `module.CapsuleIndex.build` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L79))

- **When:** `summaries`
- **True/success path:** produce embedding_adapter.embed_texts(summaries).vectors
- **False/failure path:** produce []
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 5. Line 123 - if/elif in `module.CapsuleIndex.candidates` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L123))

- **When:** `not self._ordered_ids or limit <= 0`
- **True/success path:** return []
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 6. Line 127 - conditional expression in `module.CapsuleIndex.candidates` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L127))

- **When:** `self.retrieval_mode.startswith("trained_")`
- **True/success path:** produce self.structural_encoder.project_query(query_vector)
- **False/failure path:** produce query_vector
- **Why it exists:** Configuration branch: selects behavior requested by runtime settings.

### 7. Line 174 - if/elif in `module.CapsuleIndex.candidates` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L174))

- **When:** `match is not None`
- **True/success path:** call selected_positions.append(match); call selected_position_set.add(match)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 8. Line 177 - if/elif in `module.CapsuleIndex.candidates` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L177))

- **When:** `len(selected_positions) >= limit`
- **True/success path:** stop the current loop
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 9. Line 180 - if/elif in `module.CapsuleIndex.candidates` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L180))

- **When:** `len(selected_positions) >= limit`
- **True/success path:** stop the current loop
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 10. Line 182 - if/elif in `module.CapsuleIndex.candidates` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L182))

- **When:** `position not in selected_position_set`
- **True/success path:** call selected_positions.append(position); call selected_position_set.add(position)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 11. Line 211 - conditional expression in `module.CapsuleIndex.structural_vector` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L211))

- **When:** `item`
- **True/success path:** produce item.structural_vector
- **False/failure path:** produce []
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 12. Line 225 - if/elif in `module.CapsuleIndex.exact_seed_candidates` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L225))

- **When:** `limit <= 0`
- **True/success path:** return []
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 13. Line 231 - if/elif in `module.CapsuleIndex.exact_seed_candidates` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L231))

- **When:** `not matched_by_position`
- **True/success path:** return []
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 14. Line 255 - if/elif in `module.CapsuleIndex.exact_seed_candidates` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L255))

- **When:** `position is not None`
- **True/success path:** call selected_positions.append(position); call selected_set.add(position)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 15. Line 258 - if/elif in `module.CapsuleIndex.exact_seed_candidates` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L258))

- **When:** `len(selected_positions) >= limit`
- **True/success path:** stop the current loop
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 16. Line 261 - if/elif in `module.CapsuleIndex.exact_seed_candidates` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L261))

- **When:** `len(selected_positions) >= limit`
- **True/success path:** stop the current loop
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 17. Line 263 - if/elif in `module.CapsuleIndex.exact_seed_candidates` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L263))

- **When:** `position not in selected_set`
- **True/success path:** call selected_positions.append(position); call selected_set.add(position)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 18. Line 267 - if/elif in `module.CapsuleIndex.exact_seed_candidates` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L267))

- **When:** `len(selected_positions) < limit`
- **True/success path:** set frontier = []; set queued = set(); iterate with position; then 1 more statement(s)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 19. Line 274 - if/elif in `module.CapsuleIndex.exact_seed_candidates` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L274))

- **When:** `neighbor_position is None or neighbor_position in selected_set or neighbor_position in queued`
- **True/success path:** skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 20. Line 287 - if/elif in `module.CapsuleIndex.exact_seed_candidates` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L287))

- **When:** `position in selected_set`
- **True/success path:** skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 21. Line 294 - if/elif in `module.CapsuleIndex.exact_seed_candidates` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L294))

- **When:** `neighbor_position is None or neighbor_position in selected_set or neighbor_position in queued`
- **True/success path:** skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 22. Line 306 - if/elif in `module.CapsuleIndex.exact_seed_candidates` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L306))

- **When:** `len(selected_positions) < limit`
- **True/success path:** set region_ids = list( dict.fromkeys( self._items[self._ordered_ids[position]].capsule.region_id for position in selected_positions ) ); iterate with region_id
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

### 23. Line 319 - if/elif in `module.CapsuleIndex.exact_seed_candidates` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L319))

- **When:** `len(selected_positions) >= limit`
- **True/success path:** stop the current loop
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 24. Line 321 - if/elif in `module.CapsuleIndex.exact_seed_candidates` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L321))

- **When:** `position not in selected_set`
- **True/success path:** call selected_positions.append(position); call selected_set.add(position)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 25. Line 324 - if/elif in `module.CapsuleIndex.exact_seed_candidates` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L324))

- **When:** `len(selected_positions) >= limit`
- **True/success path:** stop the current loop
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 26. Line 326 - if/elif in `module.CapsuleIndex.exact_seed_candidates` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L326))

- **When:** `len(selected_positions) < limit`
- **True/success path:** iterate with position
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 27. Line 328 - if/elif in `module.CapsuleIndex.exact_seed_candidates` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L328))

- **When:** `len(selected_positions) >= limit`
- **True/success path:** stop the current loop
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 28. Line 330 - if/elif in `module.CapsuleIndex.exact_seed_candidates` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L330))

- **When:** `position not in selected_set`
- **True/success path:** call selected_positions.append(position); call selected_set.add(position)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 29. Line 342 - conditional expression in `module.CapsuleIndex.exact_seed_candidates` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L342))

- **When:** `exact`
- **True/success path:** produce 1.0
- **False/failure path:** produce 0.5
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 30. Line 343 - conditional expression in `module.CapsuleIndex.exact_seed_candidates` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L343))

- **When:** `exact`
- **True/success path:** produce 1.0
- **False/failure path:** produce 0.0
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 31. Line 356 - conditional expression in `module.CapsuleIndex.get` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L356))

- **When:** `item`
- **True/success path:** produce item.capsule
- **False/failure path:** produce None
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

### 32. Line 367 - if/elif in `module._capsule_entity_tokens` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L367))

- **When:** `name`
- **True/success path:** call tokens.update(_tokenize(str(name)))
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 33. Line 381 - if/elif in `module._cosine_similarity` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L381))

- **When:** `not left or not right`
- **True/success path:** return 0.0
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 34. Line 387 - if/elif in `module._cosine_similarity` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L387))

- **When:** `left_norm == 0.0 or right_norm == 0.0`
- **True/success path:** return 0.0
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 35. Line 393 - if/elif in `module._normalized_matrix` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L393))

- **When:** `not vectors`
- **True/success path:** return None
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 36. Line 395 - try/except in `module._normalized_matrix` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L395))

- **When:** `the protected operation completes without a handled exception`
- **True/success path:** import numpy as np
- **False/failure path:** on ImportError: return [_l2_normalize(vector) for vector in vectors]
- **Why it exists:** Failure-handling branch: states the recovery, translation, cleanup, or propagation behavior.

### 37. Line 400 - if/elif in `module._normalized_matrix` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L400))

- **When:** `matrix.ndim != 2`
- **True/success path:** return [_l2_normalize(vector) for vector in vectors]
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 38. Line 408 - if/elif in `module._matrix_cosine_scores` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L408))

- **When:** `matrix is None`
- **True/success path:** return []
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 39. Line 410 - try/except in `module._matrix_cosine_scores` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L410))

- **When:** `the protected operation completes without a handled exception`
- **True/success path:** import numpy as np
- **False/failure path:** on ImportError: return [_cosine_similarity(query_vector, vector) for vector in matrix]
- **Why it exists:** Failure-handling branch: states the recovery, translation, cleanup, or propagation behavior.

### 40. Line 414 - if/elif in `module._matrix_cosine_scores` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L414))

- **When:** `not isinstance(matrix, np.ndarray)`
- **True/success path:** return [_cosine_similarity(query_vector, vector) for vector in matrix]
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Input-shape branch: normalizes more than one supported representation.

### 41. Line 417 - if/elif in `module._matrix_cosine_scores` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L417))

- **When:** `query.ndim != 1 or query.size == 0`
- **True/success path:** return np.zeros(matrix.shape[0], dtype=np.float32)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 42. Line 420 - if/elif in `module._matrix_cosine_scores` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L420))

- **When:** `dimension <= 0`
- **True/success path:** return np.zeros(matrix.shape[0], dtype=np.float32)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 43. Line 424 - if/elif in `module._matrix_cosine_scores` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L424))

- **When:** `norm == 0.0`
- **True/success path:** return np.zeros(matrix.shape[0], dtype=np.float32)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 44. Line 431 - conditional expression in `module._l2_normalize` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L431))

- **When:** `norm`
- **True/success path:** produce [value / norm for value in vector]
- **False/failure path:** produce list(vector)
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 45. Line 435 - try/except in `module._float_array` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L435))

- **When:** `the protected operation completes without a handled exception`
- **True/success path:** import numpy as np
- **False/failure path:** on ImportError: return list(values)
- **Why it exists:** Failure-handling branch: states the recovery, translation, cleanup, or propagation behavior.

### 46. Line 443 - try/except in `module._zero_array` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L443))

- **When:** `the protected operation completes without a handled exception`
- **True/success path:** import numpy as np
- **False/failure path:** on ImportError: return [0.0] * length
- **Why it exists:** Failure-handling branch: states the recovery, translation, cleanup, or propagation behavior.

### 47. Line 451 - if/elif in `module._increment_positions` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L451))

- **When:** `not positions`
- **True/success path:** return without a value
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 48. Line 453 - try/except in `module._increment_positions` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L453))

- **When:** `the protected operation completes without a handled exception`
- **True/success path:** import numpy as np
- **False/failure path:** on ImportError: iterate with position; return without a value
- **Why it exists:** Failure-handling branch: states the recovery, translation, cleanup, or propagation behavior.

### 49. Line 459 - if/elif in `module._increment_positions` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L459))

- **When:** `isinstance(values, np.ndarray)`
- **True/success path:** update values[np.asarray(positions, dtype=np.int64)] using values[np.asarray(positions, dtype=np.int64)] += 1.0; return without a value
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Input-shape branch: normalizes more than one supported representation.

### 50. Line 467 - try/except in `module._divide_array` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L467))

- **When:** `the protected operation completes without a handled exception`
- **True/success path:** return values / float(denominator)
- **False/failure path:** on TypeError: return [value / float(denominator) for value in values]
- **Why it exists:** Failure-handling branch: states the recovery, translation, cleanup, or propagation behavior.

### 51. Line 476 - if/elif in `module._top_position_pool` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L476))

- **When:** `limit >= length`
- **True/success path:** return list(range(length))
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 52. Line 478 - try/except in `module._top_position_pool` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L478))

- **When:** `the protected operation completes without a handled exception`
- **True/success path:** import numpy as np
- **False/failure path:** on ImportError: set highest = sorted(range(length), key=lambda position: scores[position], reverse=True)[:limit]; return list(dict.fromkeys([*matched_seeds, *highest]))
- **Why it exists:** Failure-handling branch: states the recovery, translation, cleanup, or propagation behavior.

### 53. Line 483 - if/elif in `module._top_position_pool` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L483))

- **When:** `not isinstance(scores, np.ndarray)`
- **True/success path:** set highest = sorted(range(length), key=lambda position: scores[position], reverse=True)[:limit]; return list(dict.fromkeys([*matched_seeds, *highest]))
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Entity-linking branch: changes behavior according to whether an exact graph seed is available.

### 54. Line 494 - try/except in `module._weighted_scores` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L494))

- **When:** `the protected operation completes without a handled exception`
- **True/success path:** return 0.65 * text_scores + 0.30 * entity_scores + 0.05 * source_scores
- **False/failure path:** on TypeError: return [ 0.65 * float(text) + 0.30 * float(entity) + 0.05 * float(source) for text, entity, source in zip(text_scores, entity_scores, source_scores) ]
- **Why it exists:** Failure-handling branch: states the recovery, translation, cleanup, or propagation behavior.

### 55. Line 508 - if/elif in `module._take_with_seed_coverage` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L508))

- **When:** `limit <= 0`
- **True/success path:** return []
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 56. Line 522 - if/elif in `module._take_with_seed_coverage` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L522))

- **When:** `match is not None`
- **True/success path:** call selected.append(match); call selected_ids.add(match.capsule.id)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

### 57. Line 525 - if/elif in `module._take_with_seed_coverage` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L525))

- **When:** `len(selected) >= limit`
- **True/success path:** return selected
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 58. Line 528 - if/elif in `module._take_with_seed_coverage` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L528))

- **When:** `candidate.capsule.id in selected_ids`
- **True/success path:** skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

### 59. Line 532 - if/elif in `module._take_with_seed_coverage` ([source](../../src/optimized_grag/retrieval/capsule_index.py#L532))

- **When:** `len(selected) >= limit`
- **True/success path:** stop the current loop
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

## `src/optimized_grag/retrieval/context.py`

Decisions in file: 17.

### 1. Line 50 - conditional expression in `module.OptimizedContextBuilder.build.append` ([source](../../src/optimized_grag/retrieval/context.py#L50))

- **When:** `lines`
- **True/success path:** produce 1
- **False/failure path:** produce 0
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 2. Line 51 - if/elif in `module.OptimizedContextBuilder.build.append` ([source](../../src/optimized_grag/retrieval/context.py#L51))

- **When:** `used_chars + addition > self.max_chars`
- **True/success path:** return False
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 3. Line 57 - if/elif in `module.OptimizedContextBuilder.build` ([source](../../src/optimized_grag/retrieval/context.py#L57))

- **When:** `paths`
- **True/success path:** call append("[Ranked graph evidence paths]"); iterate with index, path
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 4. Line 61 - if/elif in `module.OptimizedContextBuilder.build` ([source](../../src/optimized_grag/retrieval/context.py#L61))

- **When:** `not append(f"{index}. score={path.score:.4f} seed={seed} {path.text}")`
- **True/success path:** stop the current loop
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Entity-linking branch: changes behavior according to whether an exact graph seed is available.

### 5. Line 64 - if/elif in `module.OptimizedContextBuilder.build` ([source](../../src/optimized_grag/retrieval/context.py#L64))

- **When:** `ranked_snippets`
- **True/success path:** evaluate a nested if decision; call append("[Query-ranked source evidence]"); iterate with index, snippet
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 6. Line 65 - if/elif in `module.OptimizedContextBuilder.build` ([source](../../src/optimized_grag/retrieval/context.py#L65))

- **When:** `lines`
- **True/success path:** call append("")
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 7. Line 74 - if/elif in `module.OptimizedContextBuilder.build` ([source](../../src/optimized_grag/retrieval/context.py#L74))

- **When:** `not append(block)`
- **True/success path:** stop the current loop
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 8. Line 78 - if/elif in `module.OptimizedContextBuilder.build` ([source](../../src/optimized_grag/retrieval/context.py#L78))

- **When:** `candidates`
- **True/success path:** evaluate a nested if decision; call append("[Selected graph capsule overview]"); iterate with index, candidate
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

### 9. Line 79 - if/elif in `module.OptimizedContextBuilder.build` ([source](../../src/optimized_grag/retrieval/context.py#L79))

- **When:** `lines`
- **True/success path:** call append("")
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 10. Line 90 - if/elif in `module.OptimizedContextBuilder.build` ([source](../../src/optimized_grag/retrieval/context.py#L90))

- **When:** `not append(block)`
- **True/success path:** stop the current loop
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 11. Line 114 - if/elif in `module.OptimizedContextBuilder.rank_source_snippets` ([source](../../src/optimized_grag/retrieval/context.py#L114))

- **When:** `not text`
- **True/success path:** skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 12. Line 119 - conditional expression in `module.OptimizedContextBuilder.rank_source_snippets` ([source](../../src/optimized_grag/retrieval/context.py#L119))

- **When:** `node.id in path_node_ids`
- **True/success path:** produce 1.0
- **False/failure path:** produce 0.0
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 13. Line 123 - conditional expression in `module.OptimizedContextBuilder.rank_source_snippets` ([source](../../src/optimized_grag/retrieval/context.py#L123))

- **When:** `document_id_value is not None`
- **True/success path:** produce str(document_id_value)
- **False/failure path:** produce None
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 14. Line 134 - if/elif in `module.OptimizedContextBuilder.rank_source_snippets` ([source](../../src/optimized_grag/retrieval/context.py#L134))

- **When:** `existing is None or (snippet.score, snippet.capsule_id) > ( existing.score, existing.capsule_id, )`
- **True/success path:** set best_by_id[snippet.id] = snippet
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

### 15. Line 147 - if/elif in `module.OptimizedContextBuilder.rank_source_snippets` ([source](../../src/optimized_grag/retrieval/context.py#L147))

- **When:** `per_capsule.get(snippet.capsule_id, 0) >= self.snippets_per_capsule`
- **True/success path:** skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

### 16. Line 151 - if/elif in `module.OptimizedContextBuilder.rank_source_snippets` ([source](../../src/optimized_grag/retrieval/context.py#L151))

- **When:** `len(selected) >= self.max_source_snippets`
- **True/success path:** stop the current loop
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 17. Line 161 - if/elif in `module._cosine_token_overlap` ([source](../../src/optimized_grag/retrieval/context.py#L161))

- **When:** `not left or not right`
- **True/success path:** return 0.0
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

## `src/optimized_grag/retrieval/path_search.py`

Decisions in file: 46.

### 1. Line 63 - if/elif in `module.BoundedLocalPathSearcher.search` ([source](../../src/optimized_grag/retrieval/path_search.py#L63))

- **When:** `self.direct_seed_path_search and seed_graph is not None and exact_seeds`
- **True/success path:** set graph = seed_graph; set seeds = exact_seeds; set self.last_search_mode = "direct_exact_seed"
- **False/failure path:** set graph = self._merge_capsules(capsules); set self.last_search_mode = "capsule_merge_fallback"
- **Why it exists:** Entity-linking branch: changes behavior according to whether an exact graph seed is available.

### 2. Line 75 - if/elif in `module.BoundedLocalPathSearcher.search` ([source](../../src/optimized_grag/retrieval/path_search.py#L75))

- **When:** `seed_graph is not None and self.last_search_mode != "direct_exact_seed"`
- **True/success path:** call self._add_seed_neighborhoods( graph=graph, source=seed_graph, seed_node_ids=seed_node_ids, query_terms=query_terms, relation_query_terms=relation_query_terms, ranked_neighbors_cache=ranked_neighbors_cache, )
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Cache branch: decides whether stored work can be reused or fresh work is required.

### 3. Line 84 - if/elif in `module.BoundedLocalPathSearcher.search` ([source](../../src/optimized_grag/retrieval/path_search.py#L84))

- **When:** `not graph.nodes`
- **True/success path:** return []
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 4. Line 88 - if/elif in `module.BoundedLocalPathSearcher.search` ([source](../../src/optimized_grag/retrieval/path_search.py#L88))

- **When:** `not seeds`
- **True/success path:** set seeds = [capsule.anchor_id for capsule in capsules if capsule.anchor_id in graph.nodes]
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Entity-linking branch: changes behavior according to whether an exact graph seed is available.

### 5. Line 90 - if/elif in `module.BoundedLocalPathSearcher.search` ([source](../../src/optimized_grag/retrieval/path_search.py#L90))

- **When:** `not seeds`
- **True/success path:** set seeds = list(graph.nodes.keys())[:3]
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Entity-linking branch: changes behavior according to whether an exact graph seed is available.

### 6. Line 94 - if/elif in `module.BoundedLocalPathSearcher.search` ([source](../../src/optimized_grag/retrieval/path_search.py#L94))

- **When:** `len(seeds) > self.max_candidate_paths`
- **True/success path:** set seeds = seeds[: self.max_candidate_paths]
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Entity-linking branch: changes behavior according to whether an exact graph seed is available.

### 7. Line 100 - conditional expression in `module.BoundedLocalPathSearcher.search` ([source](../../src/optimized_grag/retrieval/path_search.py#L100))

- **When:** `index < remainder`
- **True/success path:** produce 1
- **False/failure path:** produce 0
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 8. Line 130 - if/elif in `module.BoundedLocalPathSearcher._merge_capsules` ([source](../../src/optimized_grag/retrieval/path_search.py#L130))

- **When:** `node.id not in seen_nodes and len(seen_nodes) < self.max_merged_nodes`
- **True/success path:** call ordered_nodes.append(node); call seen_nodes.add(node.id)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 9. Line 134 - if/elif in `module.BoundedLocalPathSearcher._merge_capsules` ([source](../../src/optimized_grag/retrieval/path_search.py#L134))

- **When:** `edge.source_id in seen_nodes and edge.target_id in seen_nodes`
- **True/success path:** call ordered_edges.append(edge)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 10. Line 152 - if/elif in `module.BoundedLocalPathSearcher._add_seed_neighborhoods` ([source](../../src/optimized_grag/retrieval/path_search.py#L152))

- **When:** `not unique_seeds or self.seed_expansion_depth <= 0`
- **True/success path:** return without a value
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Entity-linking branch: changes behavior according to whether an exact graph seed is available.

### 11. Line 160 - if/elif in `module.BoundedLocalPathSearcher._add_seed_neighborhoods` ([source](../../src/optimized_grag/retrieval/path_search.py#L160))

- **When:** `seed is None`
- **True/success path:** skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Entity-linking branch: changes behavior according to whether an exact graph seed is available.

### 12. Line 163 - conditional expression in `module.BoundedLocalPathSearcher._add_seed_neighborhoods` ([source](../../src/optimized_grag/retrieval/path_search.py#L163))

- **When:** `seed_index < remainder`
- **True/success path:** produce 1
- **False/failure path:** produce 0
- **Why it exists:** Entity-linking branch: changes behavior according to whether an exact graph seed is available.

### 13. Line 169 - if/elif in `module.BoundedLocalPathSearcher._add_seed_neighborhoods` ([source](../../src/optimized_grag/retrieval/path_search.py#L169))

- **When:** `depth >= self.seed_expansion_depth`
- **True/success path:** skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Entity-linking branch: changes behavior according to whether an exact graph seed is available.

### 14. Line 179 - if/elif in `module.BoundedLocalPathSearcher._add_seed_neighborhoods` ([source](../../src/optimized_grag/retrieval/path_search.py#L179))

- **When:** `discovered >= seed_budget`
- **True/success path:** stop the current loop
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Entity-linking branch: changes behavior according to whether an exact graph seed is available.

### 15. Line 183 - if/elif in `module.BoundedLocalPathSearcher._add_seed_neighborhoods` ([source](../../src/optimized_grag/retrieval/path_search.py#L183))

- **When:** `next_id not in seen`
- **True/success path:** call seen.add(next_id); update discovered using discovered += 1; call queue.append((next_id, depth + 1))
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 16. Line 199 - if/elif in `module.BoundedLocalPathSearcher._walk_from_seed` ([source](../../src/optimized_grag/retrieval/path_search.py#L199))

- **When:** `max_paths <= 0 or self.max_path_length <= 0`
- **True/success path:** return []
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 17. Line 209 - conditional expression in `module.BoundedLocalPathSearcher._walk_from_seed` ([source](../../src/optimized_grag/retrieval/path_search.py#L209))

- **When:** `depth <= remainder`
- **True/success path:** produce 1
- **False/failure path:** produce 0
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 18. Line 224 - if/elif in `module.BoundedLocalPathSearcher._walk_from_seed` ([source](../../src/optimized_grag/retrieval/path_search.py#L224))

- **When:** `next_id in node_path`
- **True/success path:** skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 19. Line 229 - if/elif in `module.BoundedLocalPathSearcher._walk_from_seed` ([source](../../src/optimized_grag/retrieval/path_search.py#L229))

- **When:** `signature in signatures`
- **True/success path:** skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 20. Line 256 - if/elif in `module.BoundedLocalPathSearcher._walk_from_seed` ([source](../../src/optimized_grag/retrieval/path_search.py#L256))

- **When:** `not expanded`
- **True/success path:** stop the current loop
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 21. Line 301 - conditional expression in `module.BoundedLocalPathSearcher._to_evidence_path` ([source](../../src/optimized_grag/retrieval/path_search.py#L301))

- **When:** `score_override is not None`
- **True/success path:** produce score_override
- **False/failure path:** produce 0.35 * overlap + 0.50 * relation_overlap + 0.15 * depth_fit
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 22. Line 313 - if/elif in `module.BoundedLocalPathSearcher._node_query_overlap` ([source](../../src/optimized_grag/retrieval/path_search.py#L313))

- **When:** `not query_terms`
- **True/success path:** return 0.0
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 23. Line 323 - if/elif in `module.BoundedLocalPathSearcher._node_terms` ([source](../../src/optimized_grag/retrieval/path_search.py#L323))

- **When:** `haystack is None`
- **True/success path:** set values = {node.id.lower()}; evaluate a nested if decision; evaluate a nested if decision; then 2 more statement(s)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 24. Line 325 - if/elif in `module.BoundedLocalPathSearcher._node_terms` ([source](../../src/optimized_grag/retrieval/path_search.py#L325))

- **When:** `name`
- **True/success path:** call values.update(name.lower().split())
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 25. Line 327 - if/elif in `module.BoundedLocalPathSearcher._node_terms` ([source](../../src/optimized_grag/retrieval/path_search.py#L327))

- **When:** `text`
- **True/success path:** call values.update(text.lower().split()[:120])
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 26. Line 340 - if/elif in `module.BoundedLocalPathSearcher._edge_query_overlap` ([source](../../src/optimized_grag/retrieval/path_search.py#L340))

- **When:** `not query_terms`
- **True/success path:** return 0.0
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 27. Line 355 - if/elif in `module.BoundedLocalPathSearcher._edge_terms` ([source](../../src/optimized_grag/retrieval/path_search.py#L355))

- **When:** `edge_terms is None`
- **True/success path:** set edge_terms = frozenset( _relation_stem(token.lower()) for value in (edge.type, relation) if value for token in str(value).replace("_", " ").split() ); set self._edge_terms_cache[cache_key] = edge_terms
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Cache branch: decides whether stored work can be reused or fresh work is required.

### 28. Line 375 - if/elif in `module.BoundedLocalPathSearcher._ranked_neighbors` ([source](../../src/optimized_grag/retrieval/path_search.py#L375))

- **When:** `ranked_neighbors_cache is not None`
- **True/success path:** set cached = ranked_neighbors_cache.get(node_id); evaluate a nested if decision
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Cache branch: decides whether stored work can be reused or fresh work is required.

### 29. Line 377 - if/elif in `module.BoundedLocalPathSearcher._ranked_neighbors` ([source](../../src/optimized_grag/retrieval/path_search.py#L377))

- **When:** `cached is not None`
- **True/success path:** return cached
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Cache branch: decides whether stored work can be reused or fresh work is required.

### 30. Line 384 - if/elif in `module.BoundedLocalPathSearcher._ranked_neighbors` ([source](../../src/optimized_grag/retrieval/path_search.py#L384))

- **When:** `len(neighbors) > self.max_seed_neighbors`
- **True/success path:** set relation_matches = []; set fallback = []; iterate with item; then 1 more statement(s)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Entity-linking branch: changes behavior according to whether an exact graph seed is available.

### 31. Line 388 - if/elif in `module.BoundedLocalPathSearcher._ranked_neighbors` ([source](../../src/optimized_grag/retrieval/path_search.py#L388))

- **When:** `self._edge_query_overlap( item[1], query_terms, relation_query_terms=relation_query_terms, ) > 0.0`
- **True/success path:** evaluate a nested if decision
- **False/failure path:** evaluate a nested if decision
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 32. Line 393 - if/elif in `module.BoundedLocalPathSearcher._ranked_neighbors` ([source](../../src/optimized_grag/retrieval/path_search.py#L393))

- **When:** `len(relation_matches) < self.max_seed_neighbors`
- **True/success path:** call relation_matches.append(item)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Entity-linking branch: changes behavior according to whether an exact graph seed is available.

### 33. Line 395 - if/elif in `module.BoundedLocalPathSearcher._ranked_neighbors` ([source](../../src/optimized_grag/retrieval/path_search.py#L395))

- **When:** `len(fallback) < self.max_seed_neighbors`
- **True/success path:** call fallback.append(item)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Entity-linking branch: changes behavior according to whether an exact graph seed is available.

### 34. Line 401 - if/elif in `module.BoundedLocalPathSearcher._ranked_neighbors` ([source](../../src/optimized_grag/retrieval/path_search.py#L401))

- **When:** `relation_only`
- **True/success path:** set ranked = sorted( neighbors, key=lambda item: ( -self._edge_query_overlap( item[1], query_terms, relation_query_terms=relation_query_terms, ), item[0], item[1].id, ), )[: self.max_seed_neighbors]
- **False/failure path:** set ranked = sorted( neighbors, key=lambda item: ( -self._edge_query_overlap( item[1], query_terms, relation_query_terms=relation_query_terms, ), -self._node_query_overlap(graph.nodes[item[0]], query_terms), item[0], item[1].id, ), )[: self.max_seed_...
- **Why it exists:** Entity-linking branch: changes behavior according to whether an exact graph seed is available.

### 35. Line 428 - if/elif in `module.BoundedLocalPathSearcher._ranked_neighbors` ([source](../../src/optimized_grag/retrieval/path_search.py#L428))

- **When:** `ranked_neighbors_cache is not None`
- **True/success path:** set ranked_neighbors_cache[node_id] = ranked
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Cache branch: decides whether stored work can be reused or fresh work is required.

### 36. Line 434 - if/elif in `module._path_text` ([source](../../src/optimized_grag/retrieval/path_search.py#L434))

- **When:** `not nodes`
- **True/success path:** return ""
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 37. Line 447 - if/elif in `module._relation_stem` ([source](../../src/optimized_grag/retrieval/path_search.py#L447))

- **When:** `value.endswith(suffix) and len(value) - len(suffix) >= 4`
- **True/success path:** return value[: -len(suffix)]
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 38. Line 459 - if/elif in `module._select_paths_with_seed_coverage` ([source](../../src/optimized_grag/retrieval/path_search.py#L459))

- **When:** `limit <= 0`
- **True/success path:** return []
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 39. Line 473 - if/elif in `module._select_paths_with_seed_coverage` ([source](../../src/optimized_grag/retrieval/path_search.py#L473))

- **When:** `match is not None`
- **True/success path:** call selected.append(match); call signatures.add(tuple(edge.id for edge in match.edges))
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 40. Line 476 - if/elif in `module._select_paths_with_seed_coverage` ([source](../../src/optimized_grag/retrieval/path_search.py#L476))

- **When:** `len(selected) >= limit`
- **True/success path:** return selected
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 41. Line 483 - conditional expression in `module._select_paths_with_seed_coverage` ([source](../../src/optimized_grag/retrieval/path_search.py#L483))

- **When:** `depth <= depth_remainder`
- **True/success path:** produce 1
- **False/failure path:** produce 0
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 42. Line 486 - if/elif in `module._select_paths_with_seed_coverage` ([source](../../src/optimized_grag/retrieval/path_search.py#L486))

- **When:** `already_selected >= depth_quota or len(selected) >= limit`
- **True/success path:** stop the current loop
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 43. Line 488 - if/elif in `module._select_paths_with_seed_coverage` ([source](../../src/optimized_grag/retrieval/path_search.py#L488))

- **When:** `len(path.edges) != depth`
- **True/success path:** skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 44. Line 491 - if/elif in `module._select_paths_with_seed_coverage` ([source](../../src/optimized_grag/retrieval/path_search.py#L491))

- **When:** `signature in signatures`
- **True/success path:** skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 45. Line 498 - if/elif in `module._select_paths_with_seed_coverage` ([source](../../src/optimized_grag/retrieval/path_search.py#L498))

- **When:** `signature in signatures`
- **True/success path:** skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 46. Line 502 - if/elif in `module._select_paths_with_seed_coverage` ([source](../../src/optimized_grag/retrieval/path_search.py#L502))

- **When:** `len(selected) >= limit`
- **True/success path:** stop the current loop
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

## `src/optimized_grag/retrieval/router.py`

Decisions in file: 8.

### 1. Line 44 - conditional expression in `module.CapsuleRouter.route` ([source](../../src/optimized_grag/retrieval/router.py#L44))

- **When:** `callable(project_structural_query)`
- **True/success path:** produce project_structural_query(query_vector)
- **False/failure path:** produce self.structural_encoder.project_query(query_vector)
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 2. Line 53 - conditional expression in `module.CapsuleRouter.route` ([source](../../src/optimized_grag/retrieval/router.py#L53))

- **When:** `query_graph_vector`
- **True/success path:** produce cosine_similarity( query_graph_vector, self.capsule_index.structural_vector(candidate.capsule.id), )
- **False/failure path:** produce 0.0
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

### 3. Line 98 - if/elif in `module._proximity_score` ([source](../../src/optimized_grag/retrieval/router.py#L98))

- **When:** `not neighbors`
- **True/success path:** return 0.0
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 4. Line 111 - if/elif in `module._take_with_seed_coverage` ([source](../../src/optimized_grag/retrieval/router.py#L111))

- **When:** `limit <= 0`
- **True/success path:** return []
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 5. Line 125 - if/elif in `module._take_with_seed_coverage` ([source](../../src/optimized_grag/retrieval/router.py#L125))

- **When:** `match is not None`
- **True/success path:** call selected.append(match); call selected_ids.add(match.capsule.id)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

### 6. Line 128 - if/elif in `module._take_with_seed_coverage` ([source](../../src/optimized_grag/retrieval/router.py#L128))

- **When:** `len(selected) >= limit`
- **True/success path:** return selected
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

### 7. Line 131 - if/elif in `module._take_with_seed_coverage` ([source](../../src/optimized_grag/retrieval/router.py#L131))

- **When:** `candidate.capsule.id in selected_ids`
- **True/success path:** skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Capsule branch: controls construction, selection, compatibility, or fallback behavior.

### 8. Line 135 - if/elif in `module._take_with_seed_coverage` ([source](../../src/optimized_grag/retrieval/router.py#L135))

- **When:** `len(selected) >= limit`
- **True/success path:** stop the current loop
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

## `src/rag/bm25/index.py`

Decisions in file: 7.

### 1. Line 57 - if/elif in `module.BM25Index.search` ([source](../../src/rag/bm25/index.py#L57))

- **When:** `not query_terms or not self._documents`
- **True/success path:** return []
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 2. Line 62 - if/elif in `module.BM25Index.search` ([source](../../src/rag/bm25/index.py#L62))

- **When:** `filters and not _matches_filters(document.metadata, filters)`
- **True/success path:** skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 3. Line 65 - if/elif in `module.BM25Index.search` ([source](../../src/rag/bm25/index.py#L65))

- **When:** `score <= 0.0`
- **True/success path:** skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 4. Line 83 - if/elif in `module.BM25Index.delete` ([source](../../src/rag/bm25/index.py#L83))

- **When:** `term_freq is not None`
- **True/success path:** iterate with term
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 5. Line 86 - if/elif in `module.BM25Index.delete` ([source](../../src/rag/bm25/index.py#L86))

- **When:** `self._document_freqs[term] <= 0`
- **True/success path:** del self._document_freqs[term]
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 6. Line 107 - if/elif in `module.BM25Index._score_document` ([source](../../src/rag/bm25/index.py#L107))

- **When:** `frequency == 0`
- **True/success path:** skip to the next loop item
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Control-flow branch: selects one of the documented runtime paths.

### 7. Line 120 - if/elif in `module.BM25Index._recompute_average_length` ([source](../../src/rag/bm25/index.py#L120))

- **When:** `not self._doc_lengths`
- **True/success path:** set self._avg_doc_length = 0.0; return without a value
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

## `src/rag/bm25/pipeline.py`

Decisions in file: 1.

### 1. Line 40 - if/elif in `module.BM25RAG.index_documents` ([source](../../src/rag/bm25/pipeline.py#L40))

- **When:** `not normalized_documents`
- **True/success path:** return report
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

## `src/rag/context.py`

Decisions in file: 2.

### 1. Line 11 - if/elif in `module.RAGContextBuilder.build` ([source](../../src/rag/context.py#L11))

- **When:** `not results`
- **True/success path:** return ""
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 2. Line 28 - if/elif in `module.RAGContextBuilder.build` ([source](../../src/rag/context.py#L28))

- **When:** `len(context) <= self.max_chars`
- **True/success path:** return context
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Budget/bounds branch: keeps work, memory, or output within a configured limit.

## `src/rag/hybrid/fusion.py`

Decisions in file: 2.

### 1. Line 25 - if/elif in `module.reciprocal_rank_fusion` ([source](../../src/rag/hybrid/fusion.py#L25))

- **When:** `result.source not in sources[result.id]`
- **True/success path:** call sources[result.id].append(result.source)
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 2. Line 27 - if/elif in `module.reciprocal_rank_fusion` ([source](../../src/rag/hybrid/fusion.py#L27))

- **When:** `result.id not in fused`
- **True/success path:** set fused[result.id] = result
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

## `src/rag/normal/pipeline.py`

Decisions in file: 2.

### 1. Line 43 - if/elif in `module.NormalRAG.index_documents` ([source](../../src/rag/normal/pipeline.py#L43))

- **When:** `not normalized_documents`
- **True/success path:** return report
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.

### 2. Line 51 - if/elif in `module.NormalRAG.index_documents` ([source](../../src/rag/normal/pipeline.py#L51))

- **When:** `not chunks`
- **True/success path:** return report
- **False/failure path:** no explicit else; continue with the statement after this if
- **Why it exists:** Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result.
