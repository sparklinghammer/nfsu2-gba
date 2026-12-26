#ifndef GUARD_FIXED_MATH_H
#define GUARD_FIXED_MATH_H

/* Angles: a turn is 0x4000, and a heading keeps 8 more bits below it. */
#define FULL_TURN       0x4000
#define HALF_TURN       0x2000
#define QUARTER_TURN    0x1000
#define ANGLE_MASK      0x3FFF
#define ANGLE(heading)  (((heading) >> 8) & ANGLE_MASK)

/* The arctangent, in 1.15 (Math_Atan2 and its copies). */
#define QUARTER_PI          0x6488      /* pi/4 */
#define THREE_QUARTER_PI    0x12D9A     /* 3 pi/4 */
#define ATAN_LINEAR         0x7DA9      /* atan(r) ~ 0.9817 r - 0.1963 r^3 */
#define ATAN_CUBE           0x1920
#define RADIANS_TO_TURN     0x1460      /* 0x4000 / (2 pi * 0x8000), in 1/65536ths */

/* The two random generators (Random_Next, Random_Below). */
#define TWISTER_WORDS       25          /* the words each keeps */
#define TWISTER_REACH       7           /* a word is renewed from the one this far ahead */
#define TWISTER_SEED_STEP   69069

/* Fixed-point numbers with twelve bits of fraction: 0x1000 is 1.0. */
#define FX_SHIFT 12
#define FX_ONE   (1 << FX_SHIFT)
#define FX_MUL(a, b) (((a) * (b)) >> FX_SHIFT)

struct Vec3
{
    s32 x, y, z;
};

/* A 3x3 matrix, nine numbers row by row. */
typedef s32 Mat3[9];

/* A rotation and a place, 48 bytes: the view's, an entity's on the ground. */
struct Transform
{
    s32 m[9];                   /* +0x00: row by row, in 1/16384ths */
    s32 x;                      /* +0x24 */
    s32 y;                      /* +0x28 */
    s32 z;                      /* +0x2C */
};

void Math_MulVectorMatrix(struct Vec3 *out, const struct Vec3 *v, const s32 *m);
void Math_CrossVector(struct Vec3 *out, const struct Vec3 *a, const struct Vec3 *b);
s32 Math_DotVector(const struct Vec3 *a, const struct Vec3 *b);

/* An inline copy of Math_ScaleVector, for code that has its body in place
 * of a call (car_physics.c). matching: the same products written out in
 * place compile to other code than the inlined copy. */
static inline void Vec3_Scale(struct Vec3 *out, const struct Vec3 *v, s32 scale)
{
    out->x = FX_MUL(v->x, scale);
    out->y = FX_MUL(v->y, scale);
    out->z = FX_MUL(v->z, scale);
}

/* 2^24 / (n + 1) (specs/NFSU2_MODEL_FORMAT.md).
 * matching: declared without const. Render_ClipSectorWalls (render_clip.c)
 * stores the second floor point's v before it reads the record's next depth
 * again to look its inverse up; the scheduler keeps that order only when the
 * table's read may alias that store. Every other file builds the same either
 * way. */
extern s32 sReciprocals[];
#define RECIPROCAL_RANGE 0x2000         /* the table covers values up to this */

struct Point2;

/* ---- the variables */

extern const s16 sSineTable[];              /* the sine over half a turn, 1.14 */
/* The masks of the TT800 generator's output. */
#define TEMPERING_B     0x2B5B2500
#define TEMPERING_C     0xDB8B0000

extern u32 gTwisterIndex;                   /* the generator's next word */
extern u32 gTwisterWords[25];               /* and its words */
extern u32 gTwister2Index;                  /* the second generator's */
extern u32 gTwister2Words[25];

/* ---- engine_box_segment.c */

/* Whether a segment crosses a turned box, and the push out of it. */
s32 Box_HitsSegment(const s32 *corners, s32 heading, s32 boxAngle, s32 x, s32 y, s32 *pushX,
                    s32 *pushY, const s32 *velocity, const s32 *otherVelocity);

/* ---- engine_matrix.c */

/* `matrix` followed by `by`, in place. */
void Matrix_MultiplyInPlace(struct Transform *matrix, const struct Transform *by);
/* `matrix` followed by `by`, into `out`. */
void Matrix_MultiplyInto(const struct Transform *matrix, const struct Transform *by,
                         struct Transform *out);
/* The rotation whose columns are the axes `x`, `y` and `z`, without translation. */
void Matrix_FromAxes(struct Transform *matrix, const struct Vec3 *x, const struct Vec3 *y,
                     const struct Vec3 *z);
/* A turn about X. */
void Matrix_TurnX(struct Transform *matrix, s32 angle);
/* A turn about Y. */
void Matrix_TurnY(struct Transform *matrix, s32 angle);
/* A turn about Z. */
void Matrix_TurnZ(struct Transform *matrix, s32 angle);
/* The translation set, the rotation kept. */
void Matrix_SetTranslation(struct Transform *matrix, const struct Vec3 *offset);
/* `source`'s rotation copied, the translation kept. */
void Matrix_CopyRotation(struct Transform *matrix, const struct Transform *source);
/* `vector` turned and moved. */
void Math_TransformVector(const struct Transform *matrix, const struct Vec3 *vector,
                          struct Vec3 *out);
/* `vector` turned only. */
void Matrix_RotateVector(const struct Transform *matrix, const struct Vec3 *vector,
                         struct Vec3 *out);

/* ---- engine_random.c */

/* The next random value. */
u32 Random_Next(void);

/* ---- engine_root.c */

/* The square root of a 32-bit value, two bits a step, at least 1. */
u32 Math_SquareRoot(u32 value);

/* ---- engine_segment.c */

/* The point of the line through `a` and `b` nearest (x, y), written to `out`. */
void Segment_NearestPoint(const struct Point2 *a, const struct Point2 *b, s32 x, s32 y,
                          struct Point2 *out);
/* TRUE when (x, y) lies in the box between x0 and x1 and between y0 and y1. */
s32 Box_Contains(s32 x0, s32 x1, s32 y0, s32 y1, s32 x, s32 y);
/* `position` pulled back along `pull` scaled by `scale` (in 1/4096ths, the product in 64 bits). */
void Math_PullBack(const struct Point2 *pull, struct Point2 *position, s32 damping, s32 scale);

/* ---- engine_shortest_turn.c */

/* The turn that brings `from` to `to`, a full turn being 0x4000. */
s32 Angle_ShortestTurn(s32 from, s32 to);

/* ---- engine_trig.c */

/* The sine of `angle`. */
s32 Math_Sin(s32 angle);
/* The cosine of `angle`. */
s32 Math_Cos(s32 angle);
/* The angle of the vector (x, y). */
s32 Math_ArcTangent(s32 y, s32 x);

/* ---- engine_turn.c */

/* A vector of three words scaled to length 1 in 1.14. */
void Vector_Normalize14(struct Vec3 *vector);

/* ---- engine_vector.c */

/* An absolute value. */
s32 Math_Abs(s32 value);
/* The cross product of two vectors of words. */
void Vector_Cross(const struct Vec3 *a, const struct Vec3 *b, struct Vec3 *out);

/* ---- engine_wide.c */

/* Whether the segment `first` (x0, y0, x1, y1) crosses `second` (u0, v0, u1, v1). */
bool32 Segments_FindCrossing(const s32 *first, const s32 *second, s32 *crossing);

/* ---- new_game.c */

/* A number from 0 to below-1 from the second twister. */
u32 Random2_Below(u32 below);

/* ---- random.c */

/* A number from 0 to below-1. */
u32 Random_Below(u32 below);

/* ---- util.c */

/* Seeds the generator. */
void Twister_Seed(u32 seed);

/* ---- vector_math.c */

void Math_SubVector(struct Vec3 *out, const struct Vec3 *a, const struct Vec3 *b);
void Math_AddVector(struct Vec3 *out, const struct Vec3 *a, const struct Vec3 *b);
/* Out = v times a number. */
void Math_ScaleVector(struct Vec3 *out, const struct Vec3 *v, s32 scale);
/* About FX_ONE / value, from the reciprocal table. */
s32 Math_Reciprocal(s32 value);

/* ---- src/data/car_lookups.c, career_money.c */

extern const u32 sTwisterMag[2];                /* 0 and 0x8EBFD028: what a word's low bit adds */
extern const u32 sTwister2Mag[2];               /* 0 and 0x8EBFD028: what a word's low bit adds */

#endif /* GUARD_FIXED_MATH_H */
