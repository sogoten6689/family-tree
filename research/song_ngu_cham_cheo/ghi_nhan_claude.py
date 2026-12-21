"""ghi(B, nhan): thêm/thay nhãn Claude; nhãn = (dong, [(cu,moi)...] Hán, loai_viet, [(cu,moi)...] Việt, tin_cay, ghi_chu)."""
import json
def ghi(B,ds):
    L=lambda f:{r["dong"]:r for r in map(json.loads,filter(str.strip,open(f"{B}/{f}")))}
    c,g=L("gan_trang.jsonl"),L("gemini.jsonl")
    try: cl=L("claude.jsonl")
    except FileNotFoundError: cl={}
    def sua(s,xs,d):
        for a,b in xs:
            assert s.count(a)==1,(d,a,s.count(a)); s=s.replace(a,b)
        return s
    trung=[]
    for d,h,v,vs,tc,gc in ds:
        hs=g[d]["han_sua"] if h=="G" else (sua(c[d]["han"],h,d) if h else "")
        vv=g[d]["viet_sua"] if vs=="G" else (sua(c[d]["viet"],vs,d) if vs else "")
        assert (v=="dung")==(not vv),d
        cl[d]=dict(dong=d,han_dung=not hs,loi_han=g[d]["loi_han"] if h=="G" else [f"{a}→{b}" for a,b in (h or [])],han_sua=hs,viet_nhan=v,viet_sua=vv,tron_y=True,tin_cay=tc,ghi_chu=gc,giam_khao="claude-opus-5-5",lo=g[d]["lo"],mu=False)
        G=(g[d]["han_sua"] if not g[d]["han_dung"] else c[d]["han"],g[d]["viet_sua"] if g[d]["viet_nhan"]!="dung" else c[d]["viet"])
        if G==(hs or c[d]["han"],vv or c[d]["viet"]): trung.append(d)
    open(f"{B}/claude.jsonl","w").writelines(json.dumps(cl[k],ensure_ascii=False)+"\n" for k in sorted(cl))
    print("ghi",len(ds),"tổng",len(cl),"trùng hẳn Gemini",trung)
