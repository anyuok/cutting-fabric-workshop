import cv2
import numpy as np

def part_boxes(mask):
    n,_,stats,_=cv2.connectedComponentsWithStats(mask.astype(np.uint8))
    if n<=1:return {}
    x,y,w,h,_=stats[1+int(np.argmax(stats[1:,cv2.CC_STAT_AREA]))]
    w=max(1,int(w)-1);h=max(1,int(h)-1)
    rectangles={'后背':(.20,.20,.80,.98),'前片':(.20,.20,.80,.98),'帽子':(.23,0,.77,.35),'画面左袖':(0,.22,.36,.95),'画面右袖':(.64,.22,1,.95),'下摆':(.18,.78,.82,1)}
    return {name:[float(x+a*w),float(y+b*h),float(x+c*w),float(y+d*h)] for name,(a,b,c,d) in rectangles.items()}
