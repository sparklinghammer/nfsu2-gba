/* The title film's script: the commands TitleScript_Run (title_effects.c) plays
 * from sTitleScript (src/data/title_script.c), a byte each, then their operands. */
#ifndef GUARD_TITLE_SCRIPT_H
#define GUARD_TITLE_SCRIPT_H

/* The title script's commands (specs/NFSU2_MODEL_FORMAT.md, section 8er). */
enum
{
    SCRIPT_WAIT,                /* until the clock is n past the last mark */
    SCRIPT_TURN,                /* the heading moved to n, 2 a frame: SCRIPT_UP or DOWN */
    SCRIPT_SET_HEADING,         /* in 100ths of a turn */
    SCRIPT_SET_DISTANCE,        /* the distance set to 500 n */
    SCRIPT_MOVE_DISTANCE,
    SCRIPT_SET_TILT,            /* the more n, the lower: TILT_TOP less 5 n hundredths of 0x4000 */
    SCRIPT_MOVE_TILT,
    SCRIPT_MOVE_BOTH,           /* distance and tilt together */
    SCRIPT_FILM,                /* the film's next frame drawn: the look it changes, and one of
                                   its choices, which nothing reads */
    SCRIPT_SET_PAINT,
    SCRIPT_SET_TINT,
    SCRIPT_END,
    SCRIPT_END_TOO
};

/* SCRIPT_TURN's way. */
#define SCRIPT_DOWN     0
#define SCRIPT_UP       1

#endif /* GUARD_TITLE_SCRIPT_H */
