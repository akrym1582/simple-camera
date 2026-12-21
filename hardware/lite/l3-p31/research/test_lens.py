from lens import *
# Synthetic coefficients only. They are never saved as camera settings.
grid=np.zeros((54,3),np.float32);grid[:,:2]=np.mgrid[-4:5,-3:3].T.reshape(-1,2)
K=np.array([[520.,0,320],[0,518.,240],[0,0,1.]])
D=np.array([-.18,.05,.001,-.002,0.])
views=[cv.projectPoints(grid,np.array([.27*math.sin(i),.36*math.cos(i),.1*i]),np.array([.5*math.sin(i),.2,11.+i%3]),K,D)[0] for i in range(16)]
p=solve((640,480),views)
assert p['rms_px']<.01 and abs(p['D'][0]-D[0])<.002
im=np.random.default_rng(5).integers(0,256,(480,640,3),np.uint8)
a=correct(im,p)
m=cv.initUndistortRectifyMap(np.array(p['K']),np.array(p['D']),None,np.array(p['newK']),(640,480),cv.CV_16SC2)
assert np.array_equal(a,cv.remap(im,*m,cv.INTER_LINEAR))
try:correct(im[:300],p)
except ValueError:pass
else:raise AssertionError
print('Synthetic calibration PASS. 64-row vs full-frame identical. Wrong size refused.')
