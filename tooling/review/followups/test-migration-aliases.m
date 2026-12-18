#import <Foundation/Foundation.h>
#import "VersionDataMigration.h"
#include <stdio.h>
#define CHECK(...) do { if (!(__VA_ARGS__)) { fprintf(stderr, "FAILED line %d\n", __LINE__); return 1; } } while (0)

static BOOL writeText(NSString *path, NSString *text) {
    return [NSFileManager.defaultManager createDirectoryAtPath:path.stringByDeletingLastPathComponent
                                  withIntermediateDirectories:YES attributes:nil error:NULL] &&
           [text writeToFile:path atomically:YES encoding:NSUTF8StringEncoding error:NULL];
}

int main(void) {
    @autoreleasepool {
        NSFileManager *fm = NSFileManager.defaultManager;
        NSString *root = [NSTemporaryDirectory() stringByAppendingPathComponent:NSUUID.UUID.UUIDString];
        @try {
            NSString *a = [root stringByAppendingPathComponent:@"real source"];
            NSString *alias = [root stringByAppendingPathComponent:@"launcher source"];
            NSString *b = [root stringByAppendingPathComponent:@"real target"];
            NSString *targetAlias = [root stringByAppendingPathComponent:@"launcher target"];
            NSString *relative = @"saves/World α/level.dat";
            NSString *src = [a stringByAppendingPathComponent:relative];
            NSString *dst = [b stringByAppendingPathComponent:relative];
            CHECK(writeText(src, @"demo data"));
            CHECK([fm createDirectoryAtPath:b withIntermediateDirectories:YES attributes:nil error:NULL]);
            CHECK([fm createSymbolicLinkAtPath:alias withDestinationPath:a error:NULL]);
            CHECK([fm createSymbolicLinkAtPath:targetAlias withDestinationPath:b error:NULL]);
            CHECK([fm createDirectoryAtPath:[a stringByAppendingPathComponent:@"saves/World α/empty"]
                 withIntermediateDirectories:YES attributes:nil error:NULL]);
            NSDictionary *r = ameVDMExecuteItem(alias, targetAlias, @"saves", @{});
            CHECK([r[@"copied"] intValue] == 1 && ![r[@"removed"] boolValue]);
            CHECK([fm fileExistsAtPath:src] && [fm fileExistsAtPath:dst]);
            r = ameVDMExecuteItem(alias, targetAlias, @"saves", @{@"removeSource":@YES});
            CHECK([r[@"identical"] intValue] == 1 && [r[@"removed"] boolValue]);
            CHECK(![fm fileExistsAtPath:src] && [fm fileExistsAtPath:alias]);
            CHECK([[NSString stringWithContentsOfFile:dst encoding:NSUTF8StringEncoding error:NULL] isEqual:@"demo data"]);
            BOOL emptyDir = NO;
            CHECK([fm fileExistsAtPath:[b stringByAppendingPathComponent:@"saves/World α/empty"] isDirectory:&emptyDir] && emptyDir);
            // A hidden legitimate file still prevents cleanup, even via the alias.
            CHECK(writeText(src, @"demo data"));
            CHECK(writeText([a stringByAppendingPathComponent:@"saves/.player"], @"not in the copy plan"));
            r = ameVDMExecuteItem(alias, targetAlias, @"saves", @{@"removeSource":@YES});
            CHECK(![r[@"removed"] boolValue] && [fm fileExistsAtPath:src]);
            puts("PASS migration through ordinary source/target aliases; hidden data retained");
        } @finally {
            [fm removeItemAtPath:root error:NULL];
        }
    }
    return 0;
}

