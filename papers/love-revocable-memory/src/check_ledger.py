import json, pathlib
import numpy as np
from ledger import RevocableLedger
ledger=RevocableLedger(2,2)
ledger.edit('a',[1,0],[1,0],authorized=True); ledger.edit('b',[.4,1],[0,1],authorized=True)
before=ledger.gram.copy()
assert not ledger.edit('a',[1,0],[0,1],authorized=False)
assert np.array_equal(ledger.gram,before)
try: ledger.edit('a',[np.nan,0],[0,1],authorized=True)
except ValueError: pass
else: raise AssertionError('Invalid event accepted')
assert np.array_equal(ledger.gram,before)
ledger.edit('a',[1,0],[0,1],authorized=True); g,c=ledger.rebuild()
assert np.allclose(ledger.gram,g) and np.allclose(ledger.cross,c)
ledger.edit('a',authorized=True,withdraw=True); assert ledger.predict('a',[1,0]) is None
assert np.allclose(ledger.gram,ledger.rebuild()[0])
# A remaining feature can itself encode withdrawn evidence: same stored-feature
# solve does not imply equality with a full replay of the neural computation.
secret=1.; lam=1.
stored_after_delete=secret/(lam+1)
reencoded_after_delete=0./(lam+1)
assert stored_after_delete!=reencoded_after_delete
result=dict(authorization_rejection=True,invalid_edit_atomic=True,replacement_equals_rebuild=True,withdrawal_denies=True,
            dependency_leak_example=dict(retained_feature_output=stored_after_delete,replayed_without_secret_output=reencoded_after_delete))
print(json.dumps(result,indent=2)); (pathlib.Path(__file__).resolve().parents[1]/'results/ledger_checks.json').write_text(json.dumps(result,indent=2))
