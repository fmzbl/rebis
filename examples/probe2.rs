use rebis_lang::*;
struct Quiet;
impl Oracle for Quiet {
    fn fire(&self, _p: &str) -> Option<String> {
        None
    }
}
fn main() {
    let srcs = [
        "([text] |(/ 26 ([sum] 24 ([ords] \"Z\")))|)",
        "([text] |([sum] 24 ([ords] \"Z\")) (/ 26)|)",
        "([text] |([sum] 24 ([ords] \"Z\")) (/ 26 1)|)",
        "([text] |([sum] 24 ([ords] \"Z\")) (/ 26 0)|)",
        "([text] |([sum] 24 ([ords] \"Z\")) (/ 26 2)|)",
        "([text] |([sum] 24 ([ords] \"Z\")) (/ 26 3)|)",
    ];
    for src in srcs {
        let expr = match parse(src) {
            Ok(e) => e,
            Err(e) => {
                println!("parse err {e}");
                continue;
            }
        };
        let mut record = Record::from_texts::<&str>(&[]);
        let result = orchestrate(&expr, &mut record, &Quiet);
        println!("{src}  =>  {:?}", result.output);
    }
}
