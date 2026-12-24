#!/usr/bin/env python3
from pathlib import Path
import json
import sys

root = Path(sys.argv[1]).resolve() / "src" / "main"
java = root / "java" / "fr" / "limbbylimb"

def replace(path, old, new, *, required=True):
    text = path.read_text()
    if old not in text:
        if required:
            raise SystemExit(f"Expected code fragment not found: {path}: {old[:90]!r}")
        return
    path.write_text(text.replace(old, new))

# 1.21.11 keeps the render-state classes directly under renderer.state.
for path in java.rglob("*.java"):
    rel = "/" + path.relative_to(java).as_posix()
    if "/mc211/" in rel:
        replace(path, "net.minecraft.client.renderer.state.level.",
                "net.minecraft.client.renderer.state.", required=False)

# The PoseStack API switches to rotate()/rotateDegrees() only in 26.1.
poses = java / "client/render/Poses.java"
replace(poses, "//? if >=1.21.11 {", "//? if >=26.1 {", required=False)
replace(poses, "//? if <1.21.11 {", "//? if <26.1 {", required=False)

# 1.21.11 still uses the 1.21.x PoseStack methods.
replace(java / "client/grab/mc211/GrabPose.java",
        "poseStack.rotateDegrees(Axis.ZP, frame.tiltRollPitch()[0]);",
        "poseStack.mulPose(Axis.ZP.rotationDegrees(frame.tiltRollPitch()[0]));")
replace(java / "client/grab/mc211/GrabPose.java",
        "poseStack.rotateDegrees(Axis.XP, frame.tiltRollPitch()[1]);",
        "poseStack.mulPose(Axis.XP.rotationDegrees(frame.tiltRollPitch()[1]));")
replace(java / "client/mob/mc211/MobModels.java",
        "poseStack.rotateDegrees(Axis.XP, -90.0F);",
        "poseStack.mulPose(Axis.XP.rotationDegrees(-90.0F));")
replace(java / "mixin/client/mc211/gore/LivingEntityRendererMixin.java",
        "poseStack.rotateDegrees(Axis.ZP, limbbylimb$jolt[0]);",
        "poseStack.mulPose(Axis.ZP.rotationDegrees(limbbylimb$jolt[0]));")
replace(java / "mixin/client/mc211/gore/LivingEntityRendererMixin.java",
        "poseStack.rotateDegrees(Axis.XP, limbbylimb$jolt[1]);",
        "poseStack.mulPose(Axis.XP.rotationDegrees(limbbylimb$jolt[1]));")

# Head-gear UV wrapping used a type introduced after 1.21.11; its optional mixin is disabled below.
grab_pose = java / "client/grab/mc211/GrabPose.java"
replace(grab_pose, "import net.minecraft.client.renderer.texture.UvMapping;\n", "", required=False)
text = grab_pose.read_text()
sig = "    public static void noteHeadGear("
start = text.find(sig)
if start >= 0:
    brace = text.find("{", start)
    depth = 0
    end = None
    for i in range(brace, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                end = i + 1
                break
    if end is None:
        raise SystemExit("Could not close GrabPose.noteHeadGear")
    grab_pose.write_text(text[:start] + text[end:])

# The first-person entity body / hands pipeline belongs to 26.1, not 1.21.11.
(java / "client/body/mc211/FirstPersonBody.java").write_text(
    "package fr.limbbylimb.client.body.mc211;\n\n"
    "import net.minecraft.world.entity.Entity;\n"
    "import net.minecraft.world.phys.Vec3;\n\n"
    "/** 1.21.11 compatibility stub; the newer first-person extraction pipeline is 26.1-only. */\n"
    "public final class FirstPersonBody {\n"
    "    private FirstPersonBody() {}\n"
    "    public static Vec3 heldEyes(Entity entity, float partialTick) { return null; }\n"
    "}\n"
)

# Prevent 26.1-only mixin sources from being compiled/loaded on 1.21.11.
dummies = {
    "mixin/client/mc211/body/LevelExtractorMixin.java": "fr.limbbylimb.mixin.client.mc211.body",
    "mixin/client/mc211/body/ModelFeatureRendererMixin.java": "fr.limbbylimb.mixin.client.mc211.body",
    "mixin/client/mc211/gore/ModelFeatureRendererMixin.java": "fr.limbbylimb.mixin.client.mc211.gore",
    "mixin/client/mc211/mob/ModelFeatureRendererMixin.java": "fr.limbbylimb.mixin.client.mc211.mob",
    "mixin/client/mc211/pose/ModelFeatureRendererMixin.java": "fr.limbbylimb.mixin.client.mc211.pose",
    "mixin/client/mc211/pose/FirstPersonHandsMixin.java": "fr.limbbylimb.mixin.client.mc211.pose",
}
for rel, package in dummies.items():
    path = java / rel
    path.write_text(
        f"package {package};\n\n"
        "/** Compatibility placeholder: the 26.1 rendering hook is not available in 1.21.11. */\n"
        f"public abstract class {path.stem} {{}}\n"
    )

# 1.21.11 uses LevelRenderer for extraction and submission.
(java / "mixin/client/mc211/LevelRendererMixin.java").write_text("""package fr.limbbylimb.mixin.client.mc211;

import com.mojang.blaze3d.vertex.PoseStack;
import fr.limbbylimb.client.ClientEvents;
import fr.limbbylimb.client.corpse.Corpses;
import fr.limbbylimb.client.grab.GrabClient;
import net.minecraft.client.Camera;
import net.minecraft.client.DeltaTracker;
import net.minecraft.client.renderer.LevelRenderer;
import net.minecraft.client.renderer.SubmitNodeCollector;
import net.minecraft.client.renderer.culling.Frustum;
import net.minecraft.client.renderer.state.LevelRenderState;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(LevelRenderer.class)
public abstract class LevelRendererMixin {
    @Inject(method = "extractVisibleEntities", at = @At("HEAD"))
    private void limbbylimb$beginFrame(Camera camera, Frustum frustum, DeltaTracker deltaTracker,
                                      LevelRenderState state, CallbackInfo ci) {
        float partialTick = deltaTracker.getGameTimeDeltaPartialTick(false);
        Corpses.beginFrame(partialTick);
        GrabClient.handOver(partialTick);
    }

    @Inject(method = "submitEntities", at = @At("TAIL"))
    private void limbbylimb$entitiesDone(PoseStack poseStack, LevelRenderState state,
                                         SubmitNodeCollector output, CallbackInfo ci) {
        ClientEvents.onWorldEntitiesSubmitted(output, poseStack);
    }
}
""")

# Keep the mature 1.21.x screen and world-creation implementations.
for src_rel, dst_rel, package in [
    ("client/grab/mc1/LimbWheelScreen.java", "client/grab/mc211/LimbWheelScreen.java",
     "fr.limbbylimb.client.grab.mc211"),
    ("client/dev/mc1/TestWorld.java", "client/dev/mc211/TestWorld.java",
     "fr.limbbylimb.client.dev.mc211"),
]:
    src = java / src_rel
    dst = java / dst_rel
    contents = src.read_text()
    first_line, _, rest = contents.partition("\n")
    dst.write_text(f"package {package};\n{rest}")

# Restore pre-26.1 API paths in shared code where 1.21.11 still uses the older signatures.
dev = java / "client/dev/DevGame.java"
text = dev.read_text()
for marker in [
    "return mc.getSingleplayerServer().publishServer",
    "return mc.gui.screen();",
    "mc.gui.setScreen(screen);",
    "if (mc.gui.hud.isHidden() != hidden) mc.gui.hud.toggle();",
    "Screenshot.grab(mc.gameDirectory, name, mc.gameRenderer.mainRenderTarget(), 1, message -> {});",
]:
    pos = text.find(marker)
    if pos < 0:
        raise SystemExit(f"Missing DevGame marker: {marker}")
    guard = text.rfind("//? if >=1.21.11 {", 0, pos)
    if guard < 0:
        raise SystemExit(f"Missing DevGame version guard: {marker}")
    text = text[:guard] + text[guard:].replace("//? if >=1.21.11 {", "//? if >=26.1 {", 1)
dev.write_text(text)

for rel, marker in [
    ("client/dev/BodySteps.java", "mc.gui.toastManager().clear();"),
    ("client/dev/VillagerSteps.java", "player.interactOn(villager, InteractionHand.MAIN_HAND, Vec3.ZERO);"),
    ("client/blow/Blows.java", "player.swing(InteractionHand.MAIN_HAND, player.getMainHandItem().getAttackAnimation(), false);"),
    ("server/Blows.java", "player.swing(net.minecraft.world.InteractionHand.MAIN_HAND, player.getMainHandItem().getAttackAnimation(), false);"),
    ("server/GolemRide.java", "climber.syncVelocity = true;"),
]:
    path = java / rel
    text = path.read_text()
    pos = text.find(marker)
    if pos < 0:
        raise SystemExit(f"Missing source marker: {rel}: {marker}")
    guard = text.rfind("//? if >=1.21.11 {", 0, pos)
    if guard < 0:
        raise SystemExit(f"Missing version guard in {rel}")
    text = text[:guard] + text[guard:].replace("//? if >=1.21.11 {", "//? if >=26.1 {", 1)
    path.write_text(text)

# No scoreText field exists on the 1.21.11 LivingEntityRenderState.
corpse_states = java / "client/corpse/mc211/CorpseStates.java"
replace(corpse_states, "        state.scoreText = null;\n", "", required=False)

# Register only hooks supported by the 1.21.11 rendering API.
config = root / "resources/limbbylimb-mc211.mixins.json"
data = json.loads(config.read_text())
disabled = {
    "client.mc211.body.LevelExtractorMixin",
    "client.mc211.body.ModelFeatureRendererMixin",
    "client.mc211.pose.FirstPersonHandsMixin",
    "client.mc211.pose.ModelFeatureRendererMixin",
    "client.mc211.gore.ModelFeatureRendererMixin",
    "client.mc211.mob.ModelFeatureRendererMixin",
}
data["client"] = [name for name in data["client"] if name not in disabled]
config.write_text(json.dumps(data, indent=2) + "\n")

print("Applied Minecraft 1.21.11 compatibility fixes.")


# 1.21.11-specific follow-up fixes found by the second compilation pass.
replace(java / "client/dev/BodySteps.java", "mc.getToasts().clear();", "mc.getToastManager().clear();")
replace(java / "client/render/Poses.java", "//? if <1.21.11 {", "//? if <26.1 {", required=False)

# Screenshot.grab gained a 5-argument overload in 1.21.11.
dev_game = java / "client/dev/DevGame.java"
text = dev_game.read_text()
sig = "    static void shot(Minecraft mc, String name) {"
start = text.find(sig)
if start < 0:
    raise SystemExit("DevGame.shot was not found")
brace = text.find("{", start)
depth = 0
end = None
for i in range(brace, len(text)):
    if text[i] == "{":
        depth += 1
    elif text[i] == "}":
        depth -= 1
        if depth == 0:
            end = i + 1
            break
if end is None:
    raise SystemExit("Could not locate DevGame.shot end")
method = """    static void shot(Minecraft mc, String name) {
        //? if >=26.1 {
        /*Screenshot.grab(mc.gameDirectory, name, mc.gameRenderer.mainRenderTarget(), 1, message -> {});
        *///?} else if >=1.21.11 {
        /*Screenshot.grab(mc.gameDirectory, name, mc.getMainRenderTarget(), 1, message -> {});
        *///?} else {
        Screenshot.grab(mc.gameDirectory, name, mc.getMainRenderTarget(), message -> {});
        //?}
    }"""
dev_game.write_text(text[:start] + method + text[end:])

# GameRules moved, and RegistryAccess now exposes lookupOrThrow in 1.21.11.
(java / "client/dev/mc211/TestWorld.java").write_text("""package fr.limbbylimb.client.dev.mc211;

import net.minecraft.client.Minecraft;
import net.minecraft.core.registries.Registries;
import net.minecraft.world.Difficulty;
import net.minecraft.world.level.GameType;
import net.minecraft.world.level.LevelSettings;
import net.minecraft.world.level.WorldDataConfiguration;
import net.minecraft.world.level.gamerules.GameRules;
import net.minecraft.world.flag.FeatureFlags;
import net.minecraft.world.level.levelgen.WorldOptions;
import net.minecraft.world.level.levelgen.presets.WorldPresets;

/** Creates the automatic test's world: flat, creative, peaceful, commands allowed (1.21.11). */
public final class TestWorld {
    private TestWorld() {}

    public static void create(Minecraft mc, String name) {
        mc.createWorldOpenFlows().createFreshLevel(name,
                new LevelSettings(name, GameType.CREATIVE, false, Difficulty.PEACEFUL, true,
                        new GameRules(FeatureFlags.DEFAULT_FLAGS), WorldDataConfiguration.DEFAULT),
                new WorldOptions(12345L, false, false),
                registries -> registries.lookupOrThrow(Registries.WORLD_PRESET)
                        .getOrThrow(WorldPresets.FLAT).value().createWorldDimensions(),
                null);
    }
}
""")

# Modern 1.21.11 rendering and mouse event API, while retaining Screen.render lifecycle.
(java / "client/grab/mc211/LimbWheelScreen.java").write_text("""package fr.limbbylimb.client.grab.mc211;

import com.mojang.blaze3d.platform.InputConstants;
import fr.limbbylimb.client.grab.LimbWheel;
import fr.limbbylimb.limb.Limb;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.input.MouseButtonEvent;
import net.minecraft.client.renderer.RenderPipelines;
import net.minecraft.network.chat.Component;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.LivingEntity;
import org.jetbrains.annotations.Nullable;

/** The live limb-selection wheel for Minecraft 1.21.11. */
public final class LimbWheelScreen extends Screen {
    private final LimbWheel wheel;

    public LimbWheelScreen(LivingEntity held) {
        super(Component.translatable("gui.limbbylimb.wheel.title"));
        this.wheel = new LimbWheel(held);
    }

    public LimbWheel wheel() { return wheel; }

    @Override public boolean isPauseScreen() { return false; }

    @Override public void tick() {
        if (minecraft.player == null || wheel.isStale(minecraft.player)) onClose();
    }

    public void split() {
        if (minecraft.player != null) wheel.split(minecraft.player);
        onClose();
    }

    @Override
    public void render(GuiGraphics graphics, int mouseX, int mouseY, float partialTick) {
        int cx = width / 2;
        int cy = height / 2;
        Limb hovered = hoveredAt(mouseX, mouseY);
        int r = LimbWheel.RADIUS;
        for (int i = 0; i < wheel.sectorCount(); i++) {
            Limb limb = wheel.sector(i);
            int color = !wheel.isAvailable(limb) ? LimbWheel.COLOR_MISSING
                    : limb == hovered ? LimbWheel.COLOR_HOVERED : LimbWheel.COLOR_IDLE;
            graphics.blit(RenderPipelines.GUI_TEXTURED, LimbWheel.texture(i), cx - r, cy - r,
                    0.0F, 0.0F, 2 * r, 2 * r,
                    LimbWheel.TEXTURE_SIZE, LimbWheel.TEXTURE_SIZE,
                    LimbWheel.TEXTURE_SIZE, LimbWheel.TEXTURE_SIZE, color);
        }
        for (int i = 0; i < wheel.sectorCount(); i++) {
            Limb limb = wheel.sector(i);
            float angle = LimbWheel.sectorAngle(i);
            int x = cx + Math.round(Mth.cos(angle) * LimbWheel.LABEL_RADIUS);
            int y = cy + Math.round(Mth.sin(angle) * LimbWheel.LABEL_RADIUS) - font.lineHeight / 2;
            graphics.drawCenteredString(font, Component.translatable(wheel.labelKey(limb)), x, y,
                    wheel.isAvailable(limb) ? LimbWheel.TEXT : LimbWheel.TEXT_MISSING);
        }
        boolean overSplit = LimbWheel.overSplit(mouseX - cx, mouseY - cy);
        boolean canSplit = minecraft.player != null && wheel.canSplit(minecraft.player);
        int[] b = LimbWheel.splitButton();
        graphics.fill(cx + b[0], cy + b[1], cx + b[0] + b[2], cy + b[1] + b[3],
                minecraft.player == null ? LimbWheel.COLOR_MISSING : wheel.splitColor(minecraft.player, overSplit));
        graphics.drawCenteredString(font, Component.translatable("gui.limbbylimb.wheel.split"),
                cx + b[0] + b[2] / 2, cy + b[1] + (b[3] - font.lineHeight) / 2 + 1,
                canSplit ? LimbWheel.TEXT : LimbWheel.TEXT_MISSING);
        Component middle = overSplit && canSplit ? Component.translatable("gui.limbbylimb.wheel.split.go")
                : hovered == null ? Component.translatable("gui.limbbylimb.wheel.cancel")
                : Component.translatable("gui.limbbylimb.wheel.tear");
        graphics.drawCenteredString(font, middle, cx, cy - font.lineHeight / 2, LimbWheel.TEXT);
        graphics.drawCenteredString(font, title, cx, cy - r - 8 - font.lineHeight, LimbWheel.TEXT);
        graphics.drawCenteredString(font, Component.translatable(!overSplit ? "gui.limbbylimb.wheel.hint"
                : canSplit ? "gui.limbbylimb.wheel.split.tooltip" : "gui.limbbylimb.wheel.split.unavailable"),
                cx, cy + r + 8, LimbWheel.TEXT_MISSING);
    }

    @Override
    public boolean mouseReleased(MouseButtonEvent event) {
        if (event.button() == InputConstants.MOUSE_BUTTON_RIGHT) {
            if (overSplit(event.x(), event.y())) { split(); return true; }
            Limb limb = hoveredAt(event.x(), event.y());
            if (wheel.closesOnRelease(limb)) confirm(limb);
            return true;
        }
        return super.mouseReleased(event);
    }

    @Override
    public boolean mouseClicked(MouseButtonEvent event, boolean doubleClick) {
        if (event.button() == InputConstants.MOUSE_BUTTON_LEFT) {
            if (overSplit(event.x(), event.y())) { split(); return true; }
            Limb limb = hoveredAt(event.x(), event.y());
            if (limb != null) confirm(limb);
            return true;
        }
        return super.mouseClicked(event, doubleClick);
    }

    public void confirm(@Nullable Limb limb) {
        wheel.choose(limb);
        onClose();
    }

    @Nullable
    private Limb hoveredAt(double mouseX, double mouseY) {
        return overSplit(mouseX, mouseY) ? null
                : wheel.hovered(mouseX - width / 2.0, mouseY - height / 2.0);
    }

    private boolean overSplit(double mouseX, double mouseY) {
        return LimbWheel.overSplit(mouseX - width / 2.0, mouseY - height / 2.0);
    }
}
""")

print("Applied second-pass Minecraft 1.21.11 corrections.")

# EntityRenderer in Minecraft 1.21.11 no longer uses the 26.3
# createRenderState(Entity, float) / finalizeRenderState(Entity, state) pipeline.
# Extract mob limb state at the end of getAndUpdateRenderState instead.
(java / "mixin/client/mc211/mob/EntityRendererMixin.java").write_text("""package fr.limbbylimb.mixin.client.mc211.mob;

import fr.limbbylimb.client.mob.mc211.MobModels;
import net.minecraft.client.renderer.entity.EntityRenderer;
import net.minecraft.client.renderer.entity.state.AvatarRenderState;
import net.minecraft.client.renderer.entity.state.EntityRenderState;
import net.minecraft.client.renderer.entity.state.LivingEntityRenderState;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.LivingEntity;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/** 1.21.11: mob render state is complete when getAndUpdateRenderState returns. */
@Mixin(EntityRenderer.class)
public abstract class EntityRendererMixin {
    @Inject(
            method = "getAndUpdateRenderState(Lnet/minecraft/world/entity/Entity;F)Lnet/minecraft/client/renderer/entity/state/EntityRenderState;",
            at = @At("RETURN")
    )
    private void limbbylimb$mobLimbs(Entity entity, float partialTick,
                                    CallbackInfoReturnable<EntityRenderState> cir) {
        EntityRenderState state = cir.getReturnValue();
        if (entity instanceof LivingEntity living
                && state instanceof LivingEntityRenderState livingState
                && !(state instanceof AvatarRenderState)) {
            MobModels.extract(living, livingState, partialTick);
        }
    }
}
""")

# The matching 26.3 invoker points to finalizeRenderState, which is not part
# of the 1.21.11 renderer pipeline and is unused by the 1.21.11 body stub.
(java / "mixin/client/mc211/body/EntityRendererInvoker.java").write_text("""package fr.limbbylimb.mixin.client.mc211.body;

/** 1.21.11 compatibility placeholder: finalizeRenderState is not present. */
public interface EntityRendererInvoker {}
""")

config = root / "resources/limbbylimb-mc211.mixins.json"
data = json.loads(config.read_text())
data["client"] = [
    name for name in data["client"]
    if name != "client.mc211.body.EntityRendererInvoker"
]
config.write_text(json.dumps(data, indent=2) + "\n")

print("Patched EntityRenderer Mixin for the Minecraft 1.21.11 render-state pipeline.")

# EntityRenderer.getPackedLightCoords was removed from the 1.21.11 render-state
# pipeline. Keep corpse/split culling, but do not inject the obsolete light-probe hook.
(java / "mixin/client/HiddenBodyMixin.java").write_text("""package fr.limbbylimb.mixin.client;

import fr.limbbylimb.client.corpse.Corpses;
import fr.limbbylimb.client.gore.SplitRemains;
import fr.limbbylimb.client.render.ClientTime;
import net.minecraft.client.renderer.culling.Frustum;
import net.minecraft.client.renderer.entity.EntityRenderer;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.phys.AABB;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/** 1.21.11: preserve corpse culling without the removed getPackedLightCoords hook. */
@Mixin(EntityRenderer.class)
public abstract class HiddenBodyMixin {
    @Inject(method = "shouldRender", at = @At("HEAD"), cancellable = true)
    private void limbbylimb$splitBody(Entity entity, Frustum frustum, double x, double y, double z,
                                      CallbackInfoReturnable<Boolean> cir) {
        limbbylimb$corpse(entity, frustum, x, y, z, cir);
    }

    @Unique
    private static void limbbylimb$corpse(Entity entity, Frustum frustum, double x, double y, double z,
                                          CallbackInfoReturnable<Boolean> cir) {
        if (SplitRemains.hides(entity) || Corpses.hides(entity)) {
            cir.setReturnValue(false);
            return;
        }
        AABB corpse = Corpses.box(entity, ClientTime.partialTick());
        if (corpse != null) cir.setReturnValue(entity.shouldRender(x, y, z) && frustum.isVisible(corpse));
    }
}
""")

print("Patched 1.21.11 EntityRenderer corpse culling without the removed light-probe hook.")



# Correct Mojang-mapped 1.21.11 name for EntityRenderer's entity/state extraction method.
# In Mojang mappings this method is createRenderState(Entity, float); the Yarn name
# getAndUpdateRenderState is not present in the names used by this build.
(java / "mixin/client/mc211/mob/EntityRendererMixin.java").write_text("""package fr.limbbylimb.mixin.client.mc211.mob;

import fr.limbbylimb.client.mob.mc211.MobModels;
import net.minecraft.client.renderer.entity.EntityRenderer;
import net.minecraft.client.renderer.entity.state.AvatarRenderState;
import net.minecraft.client.renderer.entity.state.EntityRenderState;
import net.minecraft.client.renderer.entity.state.LivingEntityRenderState;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.LivingEntity;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/** Extract mob limb state after EntityRenderer has created its 1.21.11 render state. */
@Mixin(EntityRenderer.class)
public abstract class EntityRendererMixin {
    @Inject(
            method = "createRenderState(Lnet/minecraft/world/entity/Entity;F)Lnet/minecraft/client/renderer/entity/state/EntityRenderState;",
            at = @At("RETURN")
    )
    private void limbbylimb$mobLimbs(Entity entity, float partialTick,
                                     CallbackInfoReturnable<EntityRenderState> cir) {
        EntityRenderState state = cir.getReturnValue();
        if (entity instanceof LivingEntity living
                && state instanceof LivingEntityRenderState livingState
                && !(state instanceof AvatarRenderState)) {
            MobModels.extract(living, livingState, partialTick);
        }
    }
}
""")

print("Corrected EntityRenderer target to the Mojang-mapped 1.21.11 createRenderState(Entity, float) method.")

# Minecraft 1.21.11 replaced Camera.alignWithEntity(float) with setup(Level, Entity, boolean, boolean, float).
# Inject after setup so camera position/rotation are already initialized.
replace(java / "mixin/client/mc211/camera/CameraMixin.java",
        "import net.minecraft.world.entity.Entity;\n",
        "import net.minecraft.world.entity.Entity;\nimport net.minecraft.world.level.Level;\n")
replace(java / "mixin/client/mc211/camera/CameraMixin.java",
        '@Inject(method = "alignWithEntity", at = @At("TAIL"))\n    private void limbbylimb$victimCamera(float partialTick, CallbackInfo ci)',
        '@Inject(method = "setup", at = @At("TAIL"))\n    private void limbbylimb$victimCamera(Level level, Entity focusedEntity, boolean thirdPerson, boolean inverseView, float partialTick, CallbackInfo ci)')
replace(java / "mixin/client/mc211/camera/CameraMixin.java",
        "VictimCamera.shot(entity(), partialTick)",
        "VictimCamera.shot(focusedEntity, partialTick)")
replace(java / "mixin/client/mc211/camera/CameraMixin.java",
        "FirstPersonBody.heldEyes(entity(), partialTick)",
        "FirstPersonBody.heldEyes(focusedEntity, partialTick)")

replace(java / "mixin/client/mc211/dev/CameraMixin.java",
        "import net.minecraft.client.Camera;\n",
        "import net.minecraft.client.Camera;\nimport net.minecraft.world.entity.Entity;\nimport net.minecraft.world.level.Level;\n")
replace(java / "mixin/client/mc211/dev/CameraMixin.java",
        '@Inject(method = "alignWithEntity", at = @At("TAIL"))\n    private void limbbylimb$testCamera(float partialTick, CallbackInfo ci)',
        '@Inject(method = "setup", at = @At("TAIL"))\n    private void limbbylimb$testCamera(Level level, Entity focusedEntity, boolean thirdPerson, boolean inverseView, float partialTick, CallbackInfo ci)')

print("Updated Minecraft 1.21.11 camera hooks from alignWithEntity to setup(Level, Entity, boolean, boolean, float).")

# The 1.21.11 PoseStack API no longer has rotateDegrees(Axis, float).
# Keep the optional iron-golem sway hook from crashing client startup when that invocation is absent.
replace(java / "mixin/client/mc211/mob/IronGolemRendererMixin.java",
        'at = @At(value = "INVOKE", target = "Lcom/mojang/blaze3d/vertex/PoseStack;rotateDegrees(Lcom/mojang/math/Axis;F)V"), index = 1)',
        'at = @At(value = "INVOKE", target = "Lcom/mojang/blaze3d/vertex/PoseStack;rotateDegrees(Lcom/mojang/math/Axis;F)V"), index = 1, require = 0)')
print("Made the obsolete iron-golem rotateDegrees hook optional on Minecraft 1.21.11.")



# 1.21.11 draws submitted entity models later, in ModelFeatureRenderer.renderModel.
# Hide missing mob parts only while each model (including armour/outer layers) is
# actually written to the vertex buffer; restore the shared model immediately after.
(java / "mixin/client/mc211/mob/ModelFeatureRendererMixin.java").write_text("""package fr.limbbylimb.mixin.client.mc211.mob;

import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import com.llamalad7.mixinextras.injector.wrapoperation.WrapOperation;
import com.llamalad7.mixinextras.sugar.Local;
import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import fr.limbbylimb.client.mob.ModelChanges;
import fr.limbbylimb.client.mob.SeparateArms;
import fr.limbbylimb.client.mob.mc211.MobModels;
import net.minecraft.client.model.Model;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.client.renderer.OutlineBufferSource;
import net.minecraft.client.renderer.SubmitNodeStorage;
import net.minecraft.client.renderer.entity.state.AvatarRenderState;
import net.minecraft.client.renderer.entity.state.LivingEntityRenderState;
import net.minecraft.client.renderer.feature.ModelFeatureRenderer;
import net.minecraft.client.renderer.rendertype.RenderType;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;

/**
 * Minecraft 1.21.11 defers model drawing until ModelFeatureRenderer.renderModel.
 * Apply Limb by Limb's missing-part pose at the actual draw call, not while the
 * LivingEntityRenderer is merely queuing the model.
 */
@Mixin(ModelFeatureRenderer.class)
public abstract class ModelFeatureRendererMixin {
    @WrapOperation(
            method = "renderModel",
            at = @At(value = "INVOKE",
                    target = "Lnet/minecraft/client/model/Model;renderToBuffer(Lcom/mojang/blaze3d/vertex/PoseStack;Lcom/mojang/blaze3d/vertex/VertexConsumer;III)V")
    )
    private void limbbylimb$mobParts(Model<?> model, PoseStack poseStack, VertexConsumer buffer,
                                     int light, int overlay, int color, Operation<Void> original,
                                     @Local(argsOnly = true) SubmitNodeStorage.ModelSubmit submit,
                                     @Local(argsOnly = true) RenderType renderType) {
        LivingEntityRenderState mob = submit.state() instanceof LivingEntityRenderState state
                && !(state instanceof AvatarRenderState) ? state : null;
        ModelChanges changes = mob == null ? null : MobModels.draw(model, mob);
        try {
            original.call(model, poseStack, buffer, light, overlay, color);
            if (mob != null && model instanceof SeparateArms.Holder arms) {
                arms.limbbylimb$separateArms().draw(model.root(), poseStack, buffer, light, overlay, color);
            }
        } finally {
            if (changes != null) {
                changes.undo();
                MobModels.drawWorn(model, mob, submit.sprite() == null ? renderType : null,
                        poseStack, buffer, light, overlay, color);
            }
        }
    }
}
""")

# Re-enable the live 1.21.11 draw hook (the generic 26.1 hook remains disabled).
config = root / "resources/limbbylimb-mc211.mixins.json"
data = json.loads(config.read_text())
hook = "client.mc211.mob.ModelFeatureRendererMixin"
if hook not in data["client"]:
    data["client"].append(hook)
config.write_text(json.dumps(data, indent=2) + "\n")
print("Restored mob limb rendering at the Minecraft 1.21.11 deferred model draw stage.")
