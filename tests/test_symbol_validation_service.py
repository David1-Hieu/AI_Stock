from __future__ import annotations

from unittest.mock import patch

import services.symbol_validation_service as svc


def main() -> None:
    listed = frozenset({"FPT", "HPG", "VNM", "VCB", "ACB", "MBB"})
    banks = frozenset({"VCB", "ACB", "MBB"})

    with patch.object(svc, "_get_listed_symbols", return_value=listed), \
         patch.object(svc, "_get_bank_symbols", return_value=banks):

        assert svc.validate_analysis_symbol("fpt")["valid"] is True
        assert svc.validate_analysis_symbol("fpt")["is_bank"] is False

        vcb = svc.validate_analysis_symbol("VCB")
        assert vcb["valid"] is True
        assert vcb["is_bank"] is True
        assert vcb["fundamental_mode"] == "bank"

        acb = svc.validate_analysis_symbol(" acb ")
        assert acb["symbol"] == "ACB"
        assert acb["is_bank"] is True

        for bad in ("AB", "ABCD", "123", "A_B", ""):
            r = svc.validate_analysis_symbol(bad)
            assert r["valid"] is False
            assert r["reason"] == "INVALID_FORMAT"

        zzz = svc.validate_analysis_symbol("ZZZ")
        assert zzz["valid"] is False
        assert zzz["reason"] == "SYMBOL_NOT_FOUND"

    print("PASS | symbol validation")
    print("PASS | bank classification")


if __name__ == "__main__":
    main()
