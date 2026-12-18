#import <Foundation/Foundation.h>

static NSString *const AirCompat264FabricMarker = @"_airCompatResolvedFabric264";

static inline BOOL AirCompat264Release(id value) {
    return [value isKindOfClass:NSString.class] &&
        [(NSString *)value rangeOfString:@"^26[.]4([.][0-9]+)?$"
                                  options:NSRegularExpressionSearch].location != NSNotFound;
}

static inline NSString *AirCompat264FabricBase(NSDictionary *child, NSDictionary *parent) {
    id base = parent[@"id"];
    if (!AirCompat264Release(base) || ![base isEqual:child[@"inheritsFrom"]] ||
        parent[@"inheritsFrom"] || ![parent[@"type"] isEqual:@"release"] ||
        ![parent[@"mainClass"] isEqual:@"net.minecraft.client.main.Main"] ||
        ![child[@"mainClass"] isEqual:@"net.fabricmc.loader.impl.launch.knot.KnotClient"]) return nil;

    id libs = child[@"libraries"];
    if (![libs isKindOfClass:NSArray.class]) return nil;
    NSUInteger fabricCount = 0;
    for (id library in libs) {
        if (![library isKindOfClass:NSDictionary.class]) continue;
        id name = library[@"name"];
        if (![name isKindOfClass:NSString.class] || ![name hasPrefix:@"net.fabricmc:fabric-loader:"]) continue;
        NSString *loaderVersion = [name substringFromIndex:[@"net.fabricmc:fabric-loader:" length]];
        if ([loaderVersion rangeOfString:@"^[0-9]+[.][0-9]+[.][0-9]+$"
                                options:NSRegularExpressionSearch].location == NSNotFound) return nil;
        ++fabricCount;
    }
    return fabricCount == 1 ? base : nil;
}

static inline NSString *AirCompat264BaseForLaunch(NSDictionary *target) {
    if (AirCompat264Release(target[@"id"]) && !target[@"inheritsFrom"] &&
        [target[@"mainClass"] isEqual:@"net.minecraft.client.main.Main"]) return target[@"id"];
    id resolved = target[AirCompat264FabricMarker];
    if (AirCompat264Release(resolved) && [resolved isEqual:target[@"inheritsFrom"]] &&
        [target[@"mainClass"] isEqual:@"net.fabricmc.loader.impl.launch.knot.KnotClient"]) return resolved;
    return nil;
}
