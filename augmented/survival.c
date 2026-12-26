/* The survival race (augmented build only; scripts/build_augmented.py): a custom circuit
 * whose opponents throw fire at the player. Four hits are borne, the fifth wrecks the car;
 * a lap done gives the whole health back.
 *
 * The cartridge holds the parts and never puts them together: an object thrown
 * (ThrownObject_Spawn, ThrownObject_Run), a health of 256 in every car (Entity_NoteDamage,
 * Entity_TakeDamage), a race ended for a car (Race_EndFor, whose results say FAILED), and a
 * thing that stands by the road and throws at the player (Thrower_Run). No name and no text
 * of a mode go with them: the rules are this build's. New here:
 *
 * - the aim. The cartridge's (ThrownObject_Throw) is for the place where the target is, and a
 *   moving car has left it when the object gets there;
 * - the look. The cartridge's object is a pale light, that nobody sees in the rain;
 * - the impact. The cartridge's (Burst_Run) writes a strength round it, on the points of a
 *   block that three of the four cities do not have and the fourth has for a few sectors only:
 *   it writes over whatever is there;
 * - who throws and when, and the health's bar. */
#include "global.h"
#include "animator.h"
#include "car_state.h"
#include "cars.h"
#include "effects.h"
#include "fixed_math.h"
#include "game_state.h"
#include "hud.h"
#include "link_exchange.h"
#include "race.h"
#include "routine_tables.h"
#include "scene.h"
#include "sound.h"
#include "track.h"
#include "world.h"
#include "screens.h"
#include "editor.h"
#include "extras.h"
#include "survival.h"

s32 Entity_TakeDamage(struct Entity *entity);
void Race_EndFor(struct Entity *entity);
void World_DrawProjectedPicture(struct World *world, struct Entity *entity,
                                struct Transform *transform, struct Vec3 *point, s32 size,
                                s32 frame, s32 kind, s32 index);

#define FULL_HEALTH         256         /* what the tracks' lists give every car */
#define HIT                 64          /* what an object takes, ThrownObject_Spawn's */

/* The throws. */
#define WAIT                512         /* less 0 to 15 a frame, as Thrower_Run: some 68 */
#define NEAREST             (3 * UNITS_A_METRE)
#define FARTHEST            (30 * UNITS_A_METRE)
#define WAY_SHIFT           16          /* a frame of flight for each 65,536 of the way, 3.2 m, */
#define LEAST_FRAMES        8           /* and these more, for the player to see it come */
#define LEAST_STEP          400         /* a race frame's; the first after a pause has a menu's */
#define AIM_ABOVE           0x1800      /* the middle of a car, over its wheels */
#define BODY_TO_ENTITY      82          /* a body's velocity as an entity's, in 256ths */

/* The object and the impact. */
#define FIRE_SIZE           0x70        /* an exhaust's flame has 0x30 */
#define FIRE_TILE           0x1D0       /* Car_DrawExhaustFlames's: always there in a race */
#define FIRE_FRAMES         6           /* of four tiles each */
#define IMPACT_SOUND        7           /* Burst_Run's */
#define IMPACT_PIECES       3           /* of smoke, an entity each */
#define SLOWED              3           /* an eighth of the speed is lost */
#define SMOKE_EVERY         4           /* frames, for a wrecked car */

/* The bar, on the page: above the map's box, in the corner that a circuit leaves free. */
#define PAGE_WIDTH          240
#define BAR_LEFT            4
#define BAR_TOP             98
#define BAR_WIDTH           48          /* with an edge of two pixels on each side */
#define BAR_HEIGHT          8           /* and of one above and below */
#define BOTH(color)         ((color) * 0x101)
#define BLACK               154         /* these are the same in the four cities' palettes */
#define RED                 230
#define GREEN               240

static bool32 IsSurvival(void)
{
    return EXTRA(EXTRA_SURVIVAL) != 0 && gRaceMode == MODE_CIRCUIT && gLinkMode == LINK_NONE
           && gContext->careerRace == 0 && gContext->quickRace == 0 && !IN_UNDERGROUND
           && !EDITOR_IS_RACE();
}

static s32 Abs(s32 value)
{
    return value < 0 ? -value : value;
}

/* How far an opponent is from the player, for the choice of the one that throws: about, as
 * the longer side and half the other. One behind counts for twice as far, as the player does
 * not see it throw. */
static s32 GetReach(const struct Entity *opponent, const struct Entity *player)
{
    s32 x = opponent->x - player->x;
    s32 z = opponent->z - player->z;
    s32 heading = ANGLE(player->heading);
    bool32 behind = (x >> 8) * (Math_Sin(heading) >> 4) + (z >> 8) * (Math_Cos(heading) >> 4) < 0;

    x = Abs(x);
    z = Abs(z);
    x = x > z ? x + (z >> 1) : z + (x >> 1);
    return behind ? x * 2 : x;
}

/* The nearest opponent in reach that is still racing, or NULL. */
static struct Entity *FindThrower(struct World *world, const struct Entity *player)
{
    struct Entity *found = NULL;
    s32 nearest = FARTHEST;
    s32 i;

    for (i = 0; i <= gOpponentCount; i++)
    {
        struct Entity *entity = &world->entities[i];
        s32 reach;

        if (i == gPlayerIndex || entity->state != ENTITY_RUNNING)
            continue;
        reach = GetReach(entity, player);
        if (reach > NEAREST && reach < nearest)
        {
            found = entity;
            nearest = reach;
        }
    }
    return found;
}

/* The velocity, along one axis, that goes `way` in so many frames of the last one's length. */
static s32 GetVelocity(s32 way, s32 frames)
{
    return (way / frames << 8) / gFrameStep;
}

/* An object thrown at the place where the player will be when it gets there. */
static void ThrowAtPlayer(struct World *world, struct Entity *source, struct Entity *player)
{
    const struct Vec3 *moving = &player->car->body.velocity;
    s32 index = ThrownObject_Spawn(world, source);
    struct Entity *object;
    s32 x, z, frames;

    if (index == NO_ENTITY)
    {
        SURVIVAL->refused++;
        return;
    }
    SURVIVAL->thrown++;
    object = &world->entities[index];
    x = player->x - object->x;
    z = player->z - object->z;
    frames = ((Abs(x) + Abs(z)) >> WAY_SHIFT) + LEAST_FRAMES;
    object->velocityX = GetVelocity(x, frames) + (moving->x * BODY_TO_ENTITY >> 8);
    object->velocityZ = GetVelocity(z, frames) + (moving->z * BODY_TO_ENTITY >> 8);
    object->velocityY = GetVelocity(player->y - AIM_ABOVE - object->y, frames);
}

static void LoseSpeed(struct CarState *car)
{
    car->body.momentum.x -= car->body.momentum.x >> SLOWED;
    car->body.momentum.z -= car->body.momentum.z >> SLOWED;
}

/* From the wreck to the results, three seconds: the car stops, in its smoke. It must not end
 * a lap then: the line would make of it a car that has finished, first perhaps. */
static void RunWreck(struct World *world, struct Entity *player)
{
    struct Vec3 middle;

    LAP_FLAGS(player->car)->stage = 0;
    LoseSpeed(player->car);
    middle.x = middle.y = middle.z = 0;
    if (gFramePhase % SMOKE_EVERY == 0)
        Piece_Throw(world, player, &middle, 1, world->view);
}

/* The race's rules, once a frame while it runs. */
static void RunRules(struct World *world)
{
    struct Entity *player = &world->entities[gPlayerIndex];
    struct CarState *car = player->car;
    struct Entity *source;

    if (player->state != ENTITY_PLAYER)
        return;
    if (car->lapsLeft < SURVIVAL->laps)
        player->health = FULL_HEALTH;
    SURVIVAL->laps = car->lapsLeft;
    if (Entity_TakeDamage(player))
    {
        SURVIVAL->hits++;
        LoseSpeed(car);
        if (player->health < 0)
        {
            player->state = ENTITY_PLAYER;  /* finished as it is now, it would have a place */
            Race_EndFor(player);
            RunWreck(world, player);        /* now: the line may be a frame away */
            return;
        }
    }
    if (SURVIVAL->wait > 0)
        SURVIVAL->wait -= Random_Next() >> 11;
    else if (gFrameStep >= LEAST_STEP && (source = FindThrower(world, player)) != NULL)
    {
        ThrowAtPlayer(world, source, player);
        SURVIVAL->wait = WAIT;
    }
}

/* The health: a fifth of the bar for each hit that the car takes, the last one with it; red
 * once two are left. */
static void DrawHealth(u8 *page, s32 health)
{
    s32 pairs = (health + HIT) * (BAR_WIDTH - 4) / 2 / (FULL_HEALTH + HIT);
    u16 color = health < 2 * HIT ? BOTH(RED) : BOTH(GREEN);
    s32 x, y;

    page += BAR_TOP * PAGE_WIDTH + BAR_LEFT;
    for (y = 0; y < BAR_HEIGHT; y++)
    {
        s32 end = y == 0 || y == BAR_HEIGHT - 1 ? 0 : pairs * 2;

        for (x = 0; x < BAR_WIDTH; x += 2)
            *(u16 *)(page + x) = x >= 2 && x - 2 < end ? color : BOTH(BLACK);
        page += PAGE_WIDTH;
    }
}

/* In place of the race frame's Hud_SetUpMode, once the entities have run. */
void Survival_SetUpMode(struct Animator *sprites)
{
    struct World *world = &gShownScreen;

    if (IsSurvival())
    {
        if (gRacePhase == RACE_RUNNING)
            RunRules(world);
        else if (gRacePhase == RACE_FAILED)
            RunWreck(world, &world->entities[gPlayerIndex]);
        else if (gRacePhase == RACE_HELD || gRacePhase == RACE_COUNTDOWN)
        {
            SURVIVAL->wait = WAIT;
            SURVIVAL->laps = 0;
            SURVIVAL->thrown = SURVIVAL->refused = SURVIVAL->hits = 0;
        }
        if (gExitCode != 0 && gScreenFade == 0 && gRacePhase == RACE_QUIT
            && gContext->restoreBumperCamera != 0)
        {
            /* a wrecked race left from the pause: the race's frame gives back the player's
             * choice of the view after a wreck alone */
            gContext->restoreBumperCamera = 0;
            gCameraOption = 1;
        }
        if (gHudShown != 0 && gExitCode == 0)
            DrawHealth(world->screen->pixels, world->entities[gPlayerIndex].health);
    }
    Hud_SetUpMode(sprites);
}

/* In place of the results' Results_CheckRecords: the times of a race under fire are not
 * those of the others. The link is left already when a linked race's results open. */
void Survival_CheckRecords(void)
{
    if (!IsSurvival() || gContext->linkResults != 0)
        Results_CheckRecords();
}

/* In place of ThrownObject_Run's Glow_Draw: the flame of an exhaust, and larger. */
void Survival_DrawFire(struct World *world, struct Entity *object, struct Transform *transform,
                       struct Vec3 *point, s32 size, s32 tile, s32 kind)
{
    World_DrawProjectedPicture(world, object, transform, point, FIRE_SIZE,
                               object->step % FIRE_FRAMES * 4 + FIRE_TILE, 1, RACE_PICTURE_FLAME);
}

/* In place of Burst_Run in the table of the entities' routines: smoke, and the sound. */
s32 Survival_RunBurst(struct World *world, struct Entity *entity)
{
    struct Vec3 middle;
    s32 i;

    middle.x = middle.y = middle.z = 0;
    for (i = 0; i < IMPACT_PIECES; i++)
        Piece_Throw(world, entity, &middle, 1, world->view);
    Sound_PlayEvent(IMPACT_SOUND, 1);
    World_UnlinkEntity(world, entity->number);
    entity->status = 0;
    return 0;
}
