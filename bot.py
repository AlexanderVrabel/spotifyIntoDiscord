import discord
from discord.ext import commands
import asyncio
import os
import subprocess
from dotenv import load_dotenv

load_dotenv()

TOKEN = os.getenv("DISCORD_TOKEN")
PIPE_PATH = os.getenv("PIPE_PATH", "/opt/spotify-bot/spotify_pipe")

# The directory where the bot will save the credential files
ENV_DIR = "/etc/librespot"

intents = discord.Intents.default()
intents.message_content = True
intents.voice_states = True
bot = commands.Bot(command_prefix="!", intents=intents)


@bot.event
async def on_ready():
    print(f"Bot is online as {bot.user}")
    # Ensure the environment directory exists
    if not os.path.exists(ENV_DIR):
        print(f"Warning: {ENV_DIR} does not exist. Please create it manually.")


@bot.event
async def on_voice_state_update(member, before, after):
    vc = member.guild.voice_client
    if vc and vc.channel:
        human_members = [m for m in vc.channel.members if not m.bot]
        if len(human_members) == 0:
            print(f"No humans left in {vc.channel.name}. Disconnecting...")
            await vc.disconnect()


# --- NEW CREDENTIAL & SYSTEMD MANAGEMENT COMMANDS ---

@bot.command()
async def setup(ctx, spotify_username: str, device_password: str):
    """Saves credentials and creates a Librespot service. MUST BE DONE IN DM."""

    # 1. Security Check: Enforce DMs to protect passwords
    if not isinstance(ctx.channel, discord.DMChannel):
        try:
            await ctx.message.delete()
        except discord.Forbidden:
            pass  # Bot lacks permission to delete messages in that channel
        return await ctx.send(
            "🚨 **SECURITY ALERT:** You must send this command to me in a **Direct Message (DM)** to protect your password. Your public message was deleted if I had permissions.")

    discord_id = str(ctx.author.id)
    env_file_path = os.path.join(ENV_DIR, f"{discord_id}.env")

    # 2. Write the credentials to the .env file
    env_content = f'SPOTIFY_USER="{spotify_username}"\nSPOTIFY_PASS="{device_password}"\n'

    try:
        # Note: The bot needs permission to write to this directory!
        with open(env_file_path, "w") as f:
            f.write(env_content)
    except PermissionError:
        return await ctx.send("❌ Server Error: The bot lacks file permissions to save your credentials.")

    # 3. Enable and Start the systemd service
    try:
        service_name = f"librespot@{discord_id}"

        # Enable it so it starts on server reboot
        subprocess.run(["sudo", "systemctl", "enable", service_name], check=True, capture_output=True)
        # Start the service right now
        subprocess.run(["sudo", "systemctl", "restart", service_name], check=True, capture_output=True)

        await ctx.send(
            f"✅ **Success!** Your personal speaker is now online.\nLook for **Server Speaker ({discord_id})** in your Spotify app.")

    except subprocess.CalledProcessError as e:
        print(f"Systemd Error: {e.stderr}")
        await ctx.send("❌ Failed to start the speaker service. Check server logs.")


@bot.command()
async def speaker_on(ctx):
    """Turns the user's personal speaker on."""
    discord_id = str(ctx.author.id)
    try:
        subprocess.run(["sudo", "systemctl", "start", f"librespot@{discord_id}"], check=True)
        await ctx.send("🔊 Your personal speaker is now **Online**.")
    except subprocess.CalledProcessError:
        await ctx.send("❌ Failed to start. Have you used `!setup` yet?")


@bot.command()
async def speaker_off(ctx):
    """Turns the user's personal speaker off."""
    discord_id = str(ctx.author.id)
    try:
        subprocess.run(["sudo", "systemctl", "stop", f"librespot@{discord_id}"], check=True)
        await ctx.send("🔇 Your personal speaker is now **Offline**.")
    except subprocess.CalledProcessError:
        await ctx.send("❌ Failed to stop the speaker.")


# --- ORIGINAL VOICE COMMANDS ---

@bot.command()
async def join(ctx):
    if ctx.author.voice:
        await ctx.author.voice.channel.connect()
        await ctx.send(f"Joined {ctx.author.voice.channel.name}")
    else:
        await ctx.send("You need to be in a voice channel first!")


@bot.command()
async def play(ctx):
    vc = ctx.voice_client
    if not vc:
        return await ctx.send("Use !join first!")

    if vc.is_playing():
        return await ctx.send("I'm already playing something! Use !stop first.")

    discord_id = str(ctx.author.id)
    user_pipe = f"/opt/spotify-bot/pipes/{discord_id}_pipe"

    # Make sure their pipe actually exists
    if not os.path.exists(user_pipe):
        return await ctx.send("❌ I can't find your audio pipe! Have you run `!setup` or `!speaker_on`?")

    await ctx.send("🔊 Hooking into your personal Spotify stream...")

    ffmpeg_options = {
        'before_options': '-f s16le -ar 44100 -ac 2',
        'options': '-loglevel warning'
    }

    # Start the persistent monitoring loop
    while vc.is_connected():
        if not vc.is_playing():
            try:
                # FIXED: Now strictly uses their personal pipe
                audio_source = discord.FFmpegPCMAudio(user_pipe, **ffmpeg_options)
                transformed_source = discord.PCMVolumeTransformer(audio_source, volume=1.0)
                vc.play(transformed_source)
                print(f"Successfully hooked into {discord_id}'s audio pipe.")
            except discord.ClientException:
                pass # Already playing, ignore
            except Exception as e:
                print(f"Pipeline sync error: {e}")

        # Wait 3 seconds before checking if the stream dropped again
        await asyncio.sleep(3)
@bot.command()
async def stop(ctx):
    vc = ctx.voice_client
    if vc:
        await vc.disconnect()
        await ctx.send("Disconnected.")


if TOKEN:
    bot.run(TOKEN)
else:
    print("Error: DISCORD_TOKEN not found in environment variables or .env file.")