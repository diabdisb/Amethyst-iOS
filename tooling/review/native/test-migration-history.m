#import <Foundation/Foundation.h>
#import <dispatch/dispatch.h>
#include <stdio.h>
#import "VersionDataMigration.h"
#import "DownloadHistoryStore.h"
#include <assert.h>

@interface AuditHistory : DownloadHistoryStore
@property(nonatomic,copy) NSString *scratchFile;
@property(nonatomic,strong) dispatch_semaphore_t readEntered;
@property(nonatomic,strong) dispatch_semaphore_t unblockRead;
@end
@implementation AuditHistory
- (NSString *)historyFilePath {
    if (self.readEntered) {
        dispatch_semaphore_signal(self.readEntered);
        dispatch_semaphore_wait(self.unblockRead, DISPATCH_TIME_FOREVER);
        self.readEntered = nil;
    }
    return self.scratchFile;
}
@end

static void writeText(NSString *path, NSString *text) {
    assert([NSFileManager.defaultManager createDirectoryAtPath:path.stringByDeletingLastPathComponent
                                  withIntermediateDirectories:YES attributes:nil error:NULL]);
    assert([text writeToFile:path atomically:YES encoding:NSUTF8StringEncoding error:NULL]);
}

int main(void) {
    @autoreleasepool {
        NSFileManager *fm=NSFileManager.defaultManager;
        NSString *root=[NSTemporaryDirectory() stringByAppendingPathComponent:NSUUID.UUID.UUIDString];
        @try {
            NSString *a=[root stringByAppendingPathComponent:@"a"], *b=[root stringByAppendingPathComponent:@"b"];
            NSString *data=[a stringByAppendingPathComponent:@"saves/world.dat"];
            NSString *copy=[b stringByAppendingPathComponent:@"saves/world.dat"];
            NSDictionary *move=@{@"removeSource":@YES};
            writeText(data,@"ABCD"); writeText(copy,@"EFGH");
            NSDictionary *result=ameVDMExecuteItem(a,b,@"saves",move);
            assert([result[@"conflict"] integerValue]==1 && ![result[@"removed"] boolValue]);
            writeText(copy,@"ABCD"); writeText([a stringByAppendingPathComponent:@"saves/.player"],@"keep me");
            result=ameVDMExecuteItem(a,b,@"saves",move);
            assert(![result[@"removed"] boolValue] && [fm fileExistsAtPath:data]);
            result=ameVDMExecuteItem(a,a,@"saves",move);
            assert(![result[@"removed"] boolValue] && [fm fileExistsAtPath:data]);
            [fm removeItemAtPath:[a stringByAppendingPathComponent:@"saves/.player"] error:NULL];
            result=ameVDMExecuteItem(a,b,@"saves",move);
            assert([result[@"removed"] boolValue] && ![fm fileExistsAtPath:data] && [fm fileExistsAtPath:copy]);

            AuditHistory *history=[AuditHistory new];
            history.scratchFile=[root stringByAppendingPathComponent:@"history.json"];
            writeText(history.scratchFile,@"[{\"name\":\"old\"}]");
            history.readEntered=dispatch_semaphore_create(0);
            history.unblockRead=dispatch_semaphore_create(0);
            dispatch_group_t work=dispatch_group_create();
            dispatch_queue_t callers=dispatch_get_global_queue(QOS_CLASS_DEFAULT,0);
            dispatch_group_async(work,callers,^{ assert([history allEntries].count > 0); });
            assert(dispatch_semaphore_wait(history.readEntered,dispatch_time(DISPATCH_TIME_NOW,NSEC_PER_SEC))==0);
            dispatch_group_async(work,callers,^{ [history recordEntryWithDictionary:@{@"name":@"new"}]; });
            dispatch_semaphore_signal(history.unblockRead);
            assert(dispatch_group_wait(work,dispatch_time(DISPATCH_TIME_NOW,4*NSEC_PER_SEC))==0);
            assert([history allEntries].count==2);
            [history clearAll]; [history recordEntryWithDictionary:@{@"name":@"only"}];
            // Wait for the actual store's serial IO queue before reading the persisted history.
            dispatch_queue_t io=(dispatch_queue_t)[history valueForKey:@"ioQueue"];
            dispatch_sync(io,^{});
            AuditHistory *reloaded=[AuditHistory new]; reloaded.scratchFile=history.scratchFile;
            NSArray *entries=[reloaded allEntries]; assert(entries.count==1 && [entries[0][@"name"] isEqual:@"only"]);
            puts("PASS migration conflict/hidden/alias preservation and download-history record/clear persistence");
        } @finally {
            [fm removeItemAtPath:root error:NULL];
        }
    }
    return 0;
}
