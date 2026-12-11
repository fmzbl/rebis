# Rebis

Rebis is a small, host-neutral language for composing model calls, agents, and
checks as inspectable programs. This Rust crate contains the parser, evaluator,
standard library, REPL, CLI, and a pinned copy of the language reference. It has
no provider SDK or network dependency; a host supplies model calls through the
`Oracle` interface.

- [Language overview](https://github.com/fmzbl/rebis-docs/blob/main/LANGUAGE.md)
- [Specification](https://github.com/fmzbl/rebis-docs/blob/main/docs/SPEC.md)
- [Tutorial](https://github.com/fmzbl/rebis-docs/blob/main/docs/GUIDE.md)
- [Form reference](https://github.com/fmzbl/rebis-docs/blob/main/docs/REFERENCE.md)
- [Standard library](https://github.com/fmzbl/rebis-docs/blob/main/docs/STD.md)
- [Host API](https://github.com/fmzbl/rebis-docs/blob/main/docs/HOSTS.md)
- [Documentation and research index](https://github.com/fmzbl/rebis-docs)

## Build and try it

Install stable Rust, then build and install the CLI:

```sh
git clone https://github.com/fmzbl/rebis.git
cd rebis
cargo install --path . --locked
```

Check an example, render a program tree, or start the REPL:

```sh
rebis check examples/incident.rebis
rebis tree '(["Compare the findings"] "Inspect the parser" "Inspect the evaluator")'
rebis repl
```

The CLI checks, typechecks, formats, renders, and runs Rebis programs. Running a
model prompt requires an oracle: the standalone CLI uses its interactive input
path, while embedding applications provide their own model/provider adapter.
Use `rebis --help` for the current command list.

## Examples and integration

Runnable programs are in [`examples/`](examples/). The crate embeds its
standard library under `std/`; import only the modules a program needs with
`(# std/loops)`, or use the library API to resolve host-owned modules.

Hosts can use `rebis_lang::Image` to retain compiled modules and definitions
across runs. The crate itself does not manage credentials, HTTP requests, tool
permissions, or filesystem access. Those policies belong to the host.

## Development

```sh
cargo fmt --all -- --check
cargo clippy --all-targets --all-features -- -D warnings
cargo test --all-features --locked
RUSTDOCFLAGS='-D warnings' cargo doc --no-deps --all-features
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for language-change requirements and
reference-snapshot updates. The canonical documentation is maintained in
[rebis-docs](https://github.com/fmzbl/rebis-docs); this crate carries a pinned
snapshot in `src/reference_docs` so it builds and exposes its reference offline.

## License

Rebis is licensed under [GPL-3.0-or-later](LICENSE).
