"""PC reference for one MIS5001 A module in one ISP mode; no default coefficients."""
import cv2 as cv
import numpy as np
import sys,json,math
from pathlib import Path

def solve(size,views):
    grid=np.zeros((54,3),np.float32)
    grid[:,:2]=np.mgrid[0:9,0:6].T.reshape(-1,2)
    if len(views)<12: raise ValueError('Need >=12 accepted images')
    rms,K,D,_,_=cv.calibrateCamera([grid]*len(views),views,size,None,None)
    if not np.isfinite(rms) or rms>1.0: raise ValueError(f'Review calibration, RMS={rms} px')
    new,roi=cv.getOptimalNewCameraMatrix(K,D,size,0,size,centerPrincipalPoint=True)
    def angle(w,f):return round(math.degrees(2*math.atan(w/(2*f))),2)
    return dict(size=size,images=len(views),rms_px=rms,K=K.tolist(),D=D.ravel().tolist(),
                newK=new.tolist(),valid_roi=list(map(int,roi)),
                approx_FOV_deg=[angle(size[i],new[i,i]) for i in (0,1)])
def read(path,gray=False):
    im=cv.imread(str(path),(cv.IMREAD_GRAYSCALE if gray else cv.IMREAD_COLOR)|cv.IMREAD_IGNORE_ORIENTATION)
    if im is None: raise ValueError(str(path))
    return im
def calibrate(folder):
    views=[]; size=None
    for f in sorted(Path(folder).iterdir()):
        if f.suffix.lower() not in ['.png','.jpg','.jpeg']:continue
        im=read(f,True)
        if size and size!=im.shape[::-1]:raise ValueError('Mixed resolutions')
        size=im.shape[::-1]
        ok,pts=cv.findChessboardCornersSB(im,(9,6))
        if ok:views.append(pts)
        else:print('Rejected',f)
    return solve(size,views)
def correct(im,p):
    w,h=p['size']
    if im.shape[:2]!=(h,w):raise ValueError('Wrong resolution')
    # Recompute just a band of the inverse map instead of allocating two full float maps.
    dst=np.empty_like(im)
    for y in range(0,h,64):
        k=np.array(p['newK'],dtype=float);k[1,2]-=y
        maps=cv.initUndistortRectifyMap(np.array(p['K'],float),np.array(p['D'],float),None,k,(w,min(64,h-y)),cv.CV_16SC2)
        dst[y:y+64]=cv.remap(im,*maps,cv.INTER_LINEAR)
    return dst
if __name__=='__main__':
    if len(sys.argv)==4 and sys.argv[1]=='calibrate':
        p=calibrate(sys.argv[2]);print(p)
        with open(sys.argv[3],'x') as f:json.dump(p,f,indent=2)
    elif len(sys.argv)==5 and sys.argv[1]=='fix':
        result=correct(read(sys.argv[3]),json.loads(Path(sys.argv[2]).read_text()))
        out=Path(sys.argv[4])
        if out.suffix.lower()!='.png':raise ValueError('Use .png')
        ok,data=cv.imencode('.png',result)
        if not ok: raise ValueError('PNG encode')
        with out.open('xb') as f:f.write(data.tobytes())
    else:sys.exit('calibrate DIRECTORY profile.json | fix profile.json INPUT OUTPUT.png')
