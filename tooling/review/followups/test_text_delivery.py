#!/usr/bin/env python3
"""Replay the source text-field selectors with synchronous UIKit test doubles."""
from pathlib import Path
import os, re, subprocess, sys, tempfile
n=Path(sys.argv[1] if len(sys.argv)>1 else ".").resolve()/"Natives"
src=(n/"TrackedTextField.m").read_text()
assert "ame156_recentlyDelivered" not in src

def take(signature, replacement, returndata=False):
    m=re.search(r"^"+re.escape(signature)+r" \{(.*?)^\}",src,re.M|re.S)
    assert m, signature
    body=m[1]
    assert body.count("@try") == 1 and body.count("@finally") == 1
    assert "airTextEnd(" in body.split("@finally",1)[1]
    body=body.replace("@try","").replace("@finally","")
    for a,b in [
        ("[super paste:sender]","uiPaste(sender)"),
        ("[super insertText:text]","uiInsert(text)"),
        ("[super offsetFromPosition:self.beginningOfDocument toPosition:self.selectedTextRange.start]","cursor"),
        ("[super offsetFromPosition:range.start toPosition:range.end]","range"),
        ("return [super insertFilteredText:text]","result = uiFiltered(text)"),
        ("return [super replaceRangeWithTextWithoutClosingTyping:range replacementText:text]","result = uiReplace(range,text)"),
        ("[self sendText:UIPasteboard.generalPasteboard.string]","sendText(readClipboard())"),
        ("[self sendMultiBackspaces:replaced]","backspace(replaced)"),
        ("[self sendMultiBackspaces:oldLength]","backspace(oldLength)"),
        ("[self sendText:text]","sendText(text)"),
        ("self.lastTextPos","lastTextPos"),("text.length","(text ? (int)strlen(text) : 0)"),
        ("BOOL","bool"),("NO","false")]:
        body=body.replace(a,b)
    # Private return expressions are only hoisted in this C adapter so the
    # already checked @finally cleanup executes, as Objective-C requires.
    assert "@" not in body and "[self" not in body and "[super" not in body
    start="int result=0;" if returndata else ""
    end="return result;" if returndata else ""
    return replacement+" {"+start+body+end+"}\n"

code=r'''
#include "AirTextDelivery.h"
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
static void insert(const char *text);
static int filtered(const char *text);
static int replace(int range, const char *text);
static void paste(int sender);
static AirTextDelivery _airTextDelivery;
static char output[128];
static unsigned used, clipboardReads, checks;
static int cursor,lastTextPos,mode;
static void sendText(const char *str) {
 if(!str)return;
 while(*str){if(used>=(sizeof(output)-1))abort(); output[used++]=*str++;}
 output[used]=0;
}
static void backspace(int n){for(int i=0;i<n;i++)sendText("<");}
static const char *readClipboard(void){++clipboardReads;return "paste";}
static void uiInsert(const char *t){
 if(mode==1) filtered(t);
 else if(mode==2) replace(2,t);
}
static void uiPaste(int sender){
 (void)sender;
 if(mode==1) filtered("paste");
 else if(mode==2) {filtered("pa");filtered("ste");}
 else if(mode==3) insert("paste");
}
static int uiFiltered(const char *s){
 if(mode==4) insert(s);
 else if(mode==5) replace(4,s);
 return 23;
}
static int uiReplace(int range,const char *s){(void)range;(void)s;return 42;}
'''
code+=take("- (void)insertText:(NSString *)text","static void insert(const char *text)")
code+=take("- (void)paste:(id)sender","static void paste(int sender)")
code+=take("- (NSRange)insertFilteredText:(NSString *)text","static int filtered(const char *text)",True)
code+=take("- (id)replaceRangeWithTextWithoutClosingTyping:(UITextRange *)range replacementText:(NSString *)text","static int replace(int range,const char *text)",True)
code+=r'''
#define CHECK(e) do{++checks;if(!(e)){fprintf(stderr,"failed at %d: %s (%s)\n",__LINE__,#e,output);return 1;}}while(0)
static void clear(int state){used=clipboardReads=cursor=lastTextPos=0;output[0]=0;mode=state;}
int main(void){
 clear(0);
 insert("l");insert("l");insert("o");insert("o");insert("");insert(NULL);
 CHECK(strcmp(output,"lloo")==0);
 CHECK(!_airTextDelivery.depth && !_airTextDelivery.privateActive);

 clear(1);
 insert("hi");
 CHECK(strcmp(output,"hi")==0 && lastTextPos==2);
 CHECK(!_airTextDelivery.depth && !_airTextDelivery.privateActive);

 clear(2);
 lastTextPos=3;
 insert("yes");
 CHECK(strcmp(output,"<<yes")==0 && lastTextPos==4);

 clear(0);
 CHECK(filtered("n")==23);
 cursor=1;
 CHECK(filtered("n")==23 && strcmp(output,"nn")==0);

 clear(0);
 paste(0);
 CHECK(strcmp(output,"paste")==0 && clipboardReads==1);
 clear(1);
 paste(0);
 CHECK(strcmp(output,"paste")==0 && !clipboardReads);

 clear(2);
 cursor=2; // advance cursor between the simulated sibling text pieces
 /* Do not model cursor advancement here: existing private-path replacement
    rules are checked separately; no clipboard/op-level duplication either way. */
 paste(0);
 CHECK(strcmp(output,"paste")==0 && !clipboardReads);

 clear(3);
 paste(0);
 CHECK(strcmp(output,"paste")==0 && clipboardReads==1);

 clear(4);
 CHECK(filtered("x")==23);
 CHECK(strcmp(output,"x")==0);
 clear(5);
 CHECK(filtered("z")==23 && strcmp(output,"z")==0); // nested private replacement is an implementation detail
 CHECK(!_airTextDelivery.depth && !_airTextDelivery.privateActive);
 clear(0);
 CHECK(replace(2,"q")==42 && strcmp(output,"<<q")==0);
 insert("q");
 CHECK(strcmp(output,"<<qq")==0 && !_airTextDelivery.depth);

 printf("%u text-field delivery checks passed\n",checks);
 return 0;
}
'''
# In a genuine two-part text flow, UIKit moves the selected position after the
# first private callback, before dispatching the next logical piece.
code=code.replace('filtered("pa");filtered("ste");','filtered("pa");cursor=lastTextPos;filtered("ste");')
with tempfile.TemporaryDirectory() as t:
    q=Path(t);(q/"test.c").write_text(code)
    subprocess.run([os.environ.get("CC","cc"),"-std=c11","-Wall","-Wextra","-Werror",
                    "-I",str(n),str(q/"test.c"),"-o",str(q/"test")],check=True)
    subprocess.run([str(q/"test")],check=True,timeout=10)

