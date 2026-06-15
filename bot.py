import discord
from discord.ext import commands
import asyncio
import os
from dotenv import load_dotenv  # Import load_dotenv

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)

load_dotenv()

TOKEN = os.getenv("DISCORD_TOKEN")
PIPE_PATH = os.getenv("PIPE_PATH", "/opt/spotify-bot/spotify_pipe") # Includes a fallback de

@bot.event
async def on_ready():
    print(f"Bot is online as {bot.user}")

@bot.command()
async def join(ctx):
    if ctx.author.voice:
        await ctx.author.voice.channel.connect()
        await ctx.send(f"Joined {ctx.author.voice.channel.name}")
    else:
        await ctx.send("You need to be in a voice channel first!")

        await asyncio.sleep(2)
@bot.command()
async def play(ctx):
    vc = ctx.voice_client
    if not vc:
        return await ctx.send("Use !join first!")
    
    if vc.is_playing():
        return await ctx.send("Already playing!")

    await ctx.send("🔊 Connecting to Spotify audio stream...")

    # We add '-reconnect' and specify raw s16le parameters BEFORE the input (-i) 
    # to force FFmpeg to wait patiently for librespot's stream data.
    ffmpeg_options = {
        'before_options': '-f s16le -ar 44100 -ac 2',
        'options': '-loglevel warning'
    }

    while vc.is_connected():
        if not vc.is_playing():
            try:
                # Open the stream source
                audio_source = discord.FFmpegPCMAudio(PIPE_PATH, **ffmpeg_options)
                
                # We wrap it in a volume transformer just to add a small buffer layer
                transformed_source = discord.PCMVolumeTransformer(audio_source, volume=1.0)
                
                vc.play(transformed_source)
                print("Successfully hooked into the audio pipe.")
            except discord.ClientException:
                # Suppress the spam if discord player is busy or resetting
                pass
            except Exception as e:
                print(f"Pipeline sync error: {e}")
                
        # Increased sleep interval so it doesn't aggressive-hammer your CPU/logs
        await asyncio.sleep(3)

@bot.command()
async def stop(ctx):
    vc = ctx.voice_client
    if vc:
        await vc.disconnect()
        await ctx.send("Disconnected.")

bot.run(TOKEN)
