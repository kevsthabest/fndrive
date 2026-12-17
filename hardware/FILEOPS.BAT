@ECHO OFF
REM FNDRIVE hardware qualification, step 2: file operations.
REM Run at the Option 6 console with N: and P: mapped and the
REM C:\FNDTEST tree present (staged originals for FC comparison).
ECHO === DIR both letters ===
DIR N:\
DIR P:\
PAUSE
ECHO === TYPE from the network ===
TYPE N:\HELLO.TXT
TYPE P:\FD.TXT
ECHO === COPY network to local, verify ===
COPY N:\BIG.BIN C:\FNDTEST\BIGCOPY.BIN
FC /B C:\FNDTEST\BIG.BIN C:\FNDTEST\BIGCOPY.BIN
ECHO === COPY local to network, verify server side later ===
COPY C:\FNDTEST\SMALL.TXT N:\SMALLUP.TXT
TYPE N:\SMALLUP.TXT
DEL N:\SMALLUP.TXT
ECHO === XCOPY the test tree ===
XCOPY C:\FNDTEST\TREE N:\TREE\ /S /E
DIR N:\TREE /S
ECHO === EDIT create and save on N: ===
ECHO Edit N:\EDITNEW.TXT, type a line, save, exit.
PAUSE
EDIT N:\EDITNEW.TXT
TYPE N:\EDITNEW.TXT
DEL N:\EDITNEW.TXT
ECHO === FILEOPS DONE ===
