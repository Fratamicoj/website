// Score potential album covers at thumbnail resolution, without changing the photos.
#import <Foundation/Foundation.h>
#import <ImageIO/ImageIO.h>
#import <CoreGraphics/CoreGraphics.h>
#import <math.h>

static double score(NSString *file) {
    NSURL *url=[NSURL fileURLWithPath:file];
    CGImageSourceRef src=CGImageSourceCreateWithURL((__bridge CFURLRef)url,NULL);
    if (!src) return -99;
    NSDictionary *opts=@{(id)kCGImageSourceCreateThumbnailFromImageAlways:@YES,
                         (id)kCGImageSourceCreateThumbnailWithTransform:@YES,
                         (id)kCGImageSourceThumbnailMaxPixelSize:@192};
    CGImageRef image=CGImageSourceCreateThumbnailAtIndex(src,0,(__bridge CFDictionaryRef)opts);
    CFRelease(src);
    if (!image) return -99;
    double width=CGImageGetWidth(image), height=CGImageGetHeight(image);
    // The card is a 1.39:1 window. Penalize shots that lose most of their frame.
    double quality=0.22*exp(-2.2*fabs(log(width/height/1.39))) + 0.12*(width>=height);
    enum { n=80 };
    unsigned char pixel[n*n*4];
    CGColorSpaceRef space=CGColorSpaceCreateDeviceRGB();
    CGContextRef c=CGBitmapContextCreate(pixel,n,n,8,n*4,space,kCGImageAlphaNoneSkipLast|kCGBitmapByteOrder32Big);
    CGColorSpaceRelease(space);
    CGContextDrawImage(c,CGRectMake(0,0,n,n),image);
    CGContextRelease(c);
    double sum=0, sum2=0, color=0, detail=0, clipped=0, last=0;
    for (int i=0;i<n*n;i++) {
        double r=pixel[i*4], g=pixel[i*4+1], b=pixel[i*4+2];
        double y=.299*r+.587*g+.114*b;
        sum+=y; sum2+=y*y;
        color+=MAX(r,MAX(g,b))-MIN(r,MIN(g,b));
        if(i%n) detail+=fabs(y-last);
        last=y;
        clipped+=y>249||y<6;
    }
    double avg=sum/(n*n);
    quality+=.08*MIN(1.,sqrt(MAX(0.,sum2/(n*n)-avg*avg))/54.);
    quality+=.09*MIN(1.,detail/(n*n*14.))+.14*MIN(1.,color/(n*n*57.));
    quality-=.48*clipped/(n*n)+.12*fabs(avg-131)/130.;
    // Leave a clear band across the bottom for the album title. Favor a
    // detailed middle distance and calm sky over dense, uniform textures.
    double bands[3]={0}, high=0;
    for (int y=0;y<n;y++) for(int x=1;x<n;x++) {
        int i=(y*n+x)*4;
        double delta=abs(pixel[i+1]-pixel[i-3]);
        bands[y*3/n]+=delta;
        if(delta>95)high++;
    }
    quality+=.095*MIN(1.,bands[1]/30000.)-.052*MIN(1.,bands[2]/35000.);
    quality+=.065*MIN(1.,MAX(0.,(bands[1]-bands[0])/17000.));
    quality-=.16*MIN(1.,high/(n*n*.04));
    CGImageRelease(image);
    return quality;
}

int main(void) {
    @autoreleasepool {
        NSData *input=[[NSFileHandle fileHandleWithStandardInput] readDataToEndOfFile];
        NSArray *paths=[NSJSONSerialization JSONObjectWithData:input options:0 error:nil];
        for (NSString *p in paths) @autoreleasepool {
            printf("%.5f\n",score(p));
        }
    }
    return 0;
}
