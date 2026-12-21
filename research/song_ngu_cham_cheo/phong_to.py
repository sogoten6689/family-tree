import sys
from PIL import Image
# cat.py <anh_dir> <out> trang:x0,y0,x1,y1 ...   (toạ độ theo ảnh hiển thị rộng 1680)
d,o,*a=sys.argv[1:];P=[]
for s in a:
    t,b=s.split(":");i=Image.open(f"{d}/{t}.jpg");k=i.width/1680;x0,y0,x1,y1=map(float,b.split(","))
    P.append(i.crop(tuple(int(v*k) for v in (x0,y0,x1,y1))).resize((int((x1-x0)*2.6),int((y1-y0)*2.6))))
im=Image.new("RGB",(sum(p.width+16 for p in P),max(p.height for p in P)),"white");x=0
for p in P: im.paste(p,(x,0));x+=p.width+16
im.save(o);print(im.size)
