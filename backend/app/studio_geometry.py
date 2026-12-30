from dataclasses import dataclass

@dataclass(frozen=True)
class Rect:
    x:int; y:int; w:int; h:int
    def valid(self):
        return min(self.x,self.y)>=0 and min(self.w,self.h)>=10 and all(v%10==0 for v in (self.x,self.y,self.w,self.h))
    def contains(self, other):
        return other.valid() and self.x<=other.x and self.y<=other.y and other.x+other.w<=self.x+self.w and other.y+other.h<=self.y+self.h
    def overlaps(self,other):
        return self.x<other.x+other.w and other.x<self.x+self.w and self.y<other.y+other.h and other.y<self.y+self.h
