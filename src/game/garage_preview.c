/* rom:0x1201D4.. -- the garage's car drawn with another profile: the profile
 * kept aside at gKeptProfile (0x030058C0) lent to the car for one drawing.
 * Readings by the code. */
#include "global.h"
#include "world.h"
#include "cars.h"
#include "memory.h"
#include "save.h"

/* rom:0x1201D4 -- the garage's car drawn with the profile at gKeptProfile
 * (0x030058C0): its own profile saved, the other copied over it, the car drawn
 * (by GaragePreview_Update when the context's packageField is 6 or 7, else its neons
 * and atlas staged), and its profile put back. */
void GaragePreview_Draw(void)
{
    struct CarProfile saved;

    Memory_Copy(&saved, &gCarProfiles[gGarageCar], sizeof(struct CarProfile), BY_BYTES);
    Memory_Copy(&gCarProfiles[gGarageCar], &gKeptProfile, sizeof(struct CarProfile), BY_BYTES);
    if (gContext->packageField == 6 || gContext->packageField == 7)
    {
        GaragePreview_Update(&gShownScreen, 0);
    }
    else
    {
        Car_CopyNeons(&gShownScreen, 0);
        Car_StageAtlas(&gShownScreen);
    }
    Memory_Copy(&gCarProfiles[gGarageCar], &saved, sizeof(struct CarProfile), BY_BYTES);
}
