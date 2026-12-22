@ECHO OFF
REM FNDRIVE hardware qualification, step 4: DOOM from N:.
REM THROTTLE 0 first: the standing Option 6 rule (THROTTLE 5 froze
REM DOOM under the synth stack). Nothing is copied to C:; the
REM executable and WAD stream from the LAZYDOG workspace.
PWRCTL THROTTLE 0
N:
CD \DOOM
DOOM.EXE
C:
