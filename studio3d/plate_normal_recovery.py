"""Additional REVIEW-ONLY normal hypotheses. Never promoted into measured material by implicit fallback."""
import numpy as np

def provisional_normals(st,lights,usable,strict_n,strict_mask,tile=2048):
    """Return a visual witness + status map: 0 unavailable, 1 strict observed, 2 weak suggestion.
    An IRLS diffuse fit is attempted ONLY on rejected pixels. Stability is estimated by removing
    each light in turn; large angular change is reason to retain unknown. No absolute albedo or
    editable approved repair is output. Persistent correlated errors still defeat these checks."""
    F,H,W,_=st.shape; out=strict_n.reshape(-1,3).copy();cls=strict_mask.ravel().astype(np.uint8)
    flat=st.reshape(F,-1,3);valid=usable.reshape(F,-1)
    def fit(y,w):
        gram=np.einsum('fp,fi,fj->pij',w,lights,lights)
        rhs=np.einsum('fp,fp,fi->pi',w,y,lights)
        eig=np.linalg.eigvalsh(gram)
        g=np.linalg.solve(gram+np.eye(3)*1e-8,rhs[:,:,None])[:,:,0]
        return g,(eig[:,0]>.018*np.maximum(eig[:,2],1e-8))&(eig[:,2]>.02)
    def normal(g):return g/np.maximum(np.linalg.norm(g,axis=1,keepdims=True),1e-8)
    ids=np.flatnonzero(cls==0)
    for start in range(0,len(ids),tile):
        ii=ids[start:start+tile]
        y=flat[:,ii]@np.array([.2126,.7152,.0722]);v=valid[:,ii]&(y>.0025)
        w=v.astype(float);g,condition=fit(y,w)
        # Wider scaled tolerance only proposes a direction; not class/material approval.
        for _ in range(3):
            err=np.abs(y-lights@g.T)
            tol=.012+.18*np.maximum(.025,y)
            w=v*np.minimum(1,tol/np.maximum(err,.00001))
            g,condition=fit(y,w)
        n=normal(g);ok=(v.sum(0)>=5)&condition&(n[:,2]>.08)&(np.linalg.norm(g,axis=1)>.01)
        pair=np.ones(len(ii),float)
        for j in range(F):
            gate=w.copy();gate[j]=0
            g2,c2=fit(y,gate);pair=np.where(v[j],np.minimum(pair,(normal(g2)*n).sum(1)),pair)
            ok&=~v[j]|c2
        ok&=pair>=np.cos(np.deg2rad(35))
        cls[ii[ok]]=2;out[ii[ok]]=n[ok]
    return out.reshape(H,W,3),cls.reshape(H,W)

