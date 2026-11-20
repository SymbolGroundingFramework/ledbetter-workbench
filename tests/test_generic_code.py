"""The same extractor reads C++, Rust, C#, Go, Java, and TypeScript shapes."""
from __future__ import annotations

from ledbetter.generic_code import parse_generic


def _kinds(records, kind):
    return {r.label for r in records if r.kind == kind}


def test_cpp_class_and_fields():
    text = """// A customer record.
class Customer {
public:
    std::string email_address;
    int postal_code;
};
"""
    records, _ = parse_generic(text, "customer.cpp", ".cpp")
    assert _kinds(records, "class") == {"Customer"}
    assert {"Customer.email_address", "Customer.postal_code"} <= _kinds(records, "property")
    assert next(r for r in records if r.kind == "class").definition.startswith("A customer record")


def test_rust_struct_and_colon_fields():
    text = """/// An employee record.
pub struct Employee {
    pub email_address: String,
    pub hire_date: String,
}
"""
    records, _ = parse_generic(text, "employee.rs", ".rs")
    assert "Employee" in _kinds(records, "class")
    assert {"Employee.email_address", "Employee.hire_date"} <= _kinds(records, "property")


def test_go_type_struct():
    text = """// A supplier record.
type Supplier struct {
    EmailAddress string
    PostalCode   string
}
"""
    records, _ = parse_generic(text, "supplier.go", ".go")
    assert "Supplier" in _kinds(records, "class")
    assert {"Supplier.EmailAddress", "Supplier.PostalCode"} <= _kinds(records, "property")


def test_csharp_properties_and_typescript():
    cs = """public class Invoice {
    public string InvoiceNumber { get; set; }
}
"""
    records, _ = parse_generic(cs, "Invoice.cs", ".cs")
    assert "Invoice" in _kinds(records, "class")
    assert "Invoice.InvoiceNumber" in _kinds(records, "property")

    ts = """interface Customer {
    email: string;
    postalCode: string;
}
"""
    records, _ = parse_generic(ts, "customer.ts", ".ts")
    assert "Customer" in _kinds(records, "class")
    assert "Customer.email" in _kinds(records, "property")


def test_no_declarations_is_a_gap_not_a_crash():
    records, gaps = parse_generic("x = 1\ny = 2\n", "script.unknownext", ".unknownext")
    assert records == []
    assert gaps and "no type declarations" in gaps[0].reason


def test_pipeline_parses_non_python_code(tmp_path):
    from ledbetter.pipeline import run_discover, run_ingest
    from ledbetter.store import Store

    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "service.rs").write_text(
        "/// A customer record.\npub struct Customer {\n    pub email_address: String,\n}\n",
        encoding="utf-8")
    (corpus / "billing.cpp").write_text(
        "// A billing account.\nclass Account {\npublic:\n    int account_id;\n};\n",
        encoding="utf-8")
    (corpus / "supplier.go").write_text(
        "type Supplier struct {\n    EmailAddress string\n}\n", encoding="utf-8")

    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))

    extractors = {r[0] for r in store.conn.execute(
        "SELECT DISTINCT extractor FROM type_candidate WHERE extractor LIKE 'code:%'")}
    assert {"code:rust", "code:cpp", "code:go"} <= extractors
    labels = {r[0] for r in store.conn.execute(
        "SELECT label FROM type_candidate WHERE kind='class'")}
    assert {"Customer", "Account", "Supplier"} <= labels
    gap = store.conn.execute(
        "SELECT reason FROM gap_item WHERE reason LIKE '%Python is the only%'").fetchone()
    assert gap is None
    store.close()
