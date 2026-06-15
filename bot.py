import discord
from discord.ext import commands
import asyncio
import os
from dotenv import load_dotenv

load_dotenv()

TOKEN = os.getenv("DISCORD_TOKEN")
PIPE_PATH = os.getenv("PIPE_PATH", "/opt/spotify-bot/spotify_pipe")

intents = discord.Intents.default()
intents.message_content = True
intents.voice_states = True  # CRITICAL: This must be True to detect user movement
bot = commands.Bot(command_prefix="!", intents=intents)


@bot.event
async def on_ready():
    print(f"Bot is online as {bot.user}")


@bot.event
async def on_voice_state_update(member, before, after):
    """
    Triggers automatically when someone leaves or joins a voice channel.
    Checks if the bot is left alone in its channel.
    """
    # Find the bot's current voice client for this server (guild)
    vc = member.guild.voice_client

    if vc and vc.channel:
        # Check if the channel the bot is in now has only 1 member (which would be the bot itself)
        # We filter out other bots just in case, counting only human members
        human_members = [m for m in vc.channel.members if not m.bot]

        if len(human_members) == 0:
            print(f"No humans left in {vc.channel.name}. Disconnecting...")
            await vc.disconnect()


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
        return await ctx.send("Already playing!")

    await ctx.send("🔊 Connecting to Spotify audio stream...")

    ffmpeg_options = {
        'before_options': '-f s16le -ar 44100 -ac 2',
        'options': '-loglevel warning'
    }

    while vc.is_connected():
        if not vc.is_playing():
            try:
                audio_source = discord.FFmpegPCMAudio(PIPE_PATH, **ffmpeg_options)
                transformed_source = discord.PCMVolumeTransformer(audio_source, volume=1.0)
                vc.play(transformed_source)
                print("Successfully hooked into the audio pipe.")
            except discord.ClientException:
                pass
            except Exception as e:
                print(f"Pipeline sync error: {e}")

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