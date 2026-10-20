use rebis_lang::*;
struct Quiet;
impl Oracle for Quiet {
    fn fire(&self, _p: &str) -> Option<String> {
        None
    }
}
fn main() {
    let srcs = [
        "(= xs ,([ords] \"AB\") ([text] ,xs))",
        "(= xs '(65 66) ([text] ,xs))",
        "(= n 2 ([text] ,([cons] ([sum] 65 n) '(66))))",
        "(= n 2 (= m 3 ([text] ,([cons] ([sum] 65 n m) '(66)))))",
        "(= xs '(65 66) ([text] ,([cons] 64 xs)))",
        "(= xs '(65 66) ([text] ,([flat] xs)))",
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
