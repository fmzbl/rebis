"""Revocable fixed-feature evidence, with explicit authorization supplied by the caller.

This is neither identity authentication nor neural-weight unlearning. Callers must
authenticate events before passing authorized=True. Retained keys/values are data.
"""
import numpy as np

class RevocableLedger:
    def __init__(self,key_dim,value_dim,regularizer=.01):
        self.d=key_dim; self.m=value_dim; self.lam=regularizer
        self.gram=np.eye(key_dim)*regularizer; self.cross=np.zeros((key_dim,value_dim))
        self.records={}
    def _remove(self,recipient):
        old=self.records.pop(recipient,None)
        if old is not None:
            k,v,w=old; self.gram-=w*np.outer(k,k); self.cross-=w*np.outer(k,v)
    def edit(self,recipient,key=None,value=None,weight=1.,*,authorized=False,withdraw=False):
        if not authorized: return False
        if not withdraw:
            key=np.asarray(key,dtype=float); value=np.asarray(value,dtype=float)
            if key.shape!=(self.d,) or value.shape!=(self.m,) or not np.isfinite(key).all() or not np.isfinite(value).all() or not np.isfinite(weight) or weight<=0:
                raise ValueError('Invalid evidence; state unchanged')
        self._remove(recipient)
        if not withdraw:
            self.records[recipient]=(key.copy(),value.copy(),float(weight))
            self.gram+=weight*np.outer(key,key); self.cross+=weight*np.outer(key,value)
        return True
    def matrix(self):
        return np.linalg.solve((self.gram+self.gram.T)/2,self.cross)
    def predict(self,recipient,key):
        # Authorization is a hard external boundary, never a confidence score.
        if recipient not in self.records: return None
        return np.asarray(key)@self.matrix()
    def rebuild(self):
        g=np.eye(self.d)*self.lam; c=np.zeros((self.d,self.m))
        for k,v,w in self.records.values(): g+=w*np.outer(k,k); c+=w*np.outer(k,v)
        return g,c

if __name__=='__main__':
    ledger=RevocableLedger(2,3)
    ledger.edit('recipient-a',[1,0],[1,0,0],authorized=True)
    print('Before revision:',ledger.predict('recipient-a',[1,0]))
    ledger.edit('recipient-a',[1,0],[0,1,0],authorized=True)
    print('After revision:',ledger.predict('recipient-a',[1,0]))
    ledger.edit('recipient-a',authorized=True,withdraw=True)
    print('After withdrawal:',ledger.predict('recipient-a',[1,0]))
