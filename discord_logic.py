import discord
import json
import asyncio
from discord.ext import commands

class DiscordSelfBot:
    def __init__(self):
        """
        Initialize the Discord self bot with configuration and setup.
        Loads config from config.json and sets up the bot.
        """
        self.config = self._load_config()
        self.token = self.config.get('credentials', {}).get('Token', '')
        self.prefix = '!'

        # Setup bot with self_bot=True
        self.client = commands.Bot(
            command_prefix=self.prefix,
            self_bot=True
        )
        self.client.remove_command("help")

        # Setup events and commands
        self._setup_events()
        self._setup_commands()

    def _load_config(self) -> dict:
        """
        Load configuration from config.json file.
        Returns:
            dict: Configuration dictionary
        """
        try:
            with open("config.json") as f:
                return json.load(f)
        except FileNotFoundError:
            raise FileNotFoundError("config.json not found")
        except json.JSONDecodeError:
            raise ValueError("Invalid JSON in config.json")

    async def _get_or_fetch_channel(self, channel_id: int):
        """Helper to retrieve a channel even if it isn't cached in memory."""
        channel = self.client.get_channel(channel_id)
        if channel is None:
            try:
                channel = await self.client.fetch_channel(channel_id)
            except Exception as e:
                print(f"-> Error fetching channel {channel_id}: {e}")
        return channel

    def _setup_events(self):
        """
        Setup event handlers for the bot.
        Uses decorator pattern to register events with the client.
        """

        @self.client.event
        async def on_ready():
            """Called when the bot is ready and connected to Discord"""
            ready_message = f"Logged in as {self.client.user.name}"
            print(ready_message)
            print("Bot is ready and listening...")

        @self.client.event
        async def on_message(message):
            await self.client.process_commands(message)

            #"production"
            source_channel_ids = [1104477384838758633]
            destination_channel_id = 1331274153638232231
            #"test"
            #source_channel_ids = [1259607738040979489]
            #destination_channel_id = 1338207422694559747
            if message.channel.id in source_channel_ids:
                print(f"\n[DETECTED] Event in channel ID: {message.channel.id}")

                try:
                    message_to_process = message

                    # IF PAYLOAD IS EMPTY: Force-fetch the fresh message object from Discord history
                    if not message.content and not message.attachments and not message.embeds:
                        print("-> Received empty payload from Gateway. Fetching fresh message via history...")
                        await asyncio.sleep(1.5)  # Brief pause to allow webhook/embed to populate
                        try:
                            async for hist_msg in message.channel.history(limit=5):
                                if hist_msg.id == message.id:
                                    message_to_process = hist_msg
                                    print("-> Successfully fetched full message payload from history!")
                                    break
                        except Exception as e:
                            print(f"-> Failed to fetch history: {e}")

                    # Log state after fetch attempt
                    print(f"-> Process Content: {repr(message_to_process.content)}")
                    print(f"-> Process Attachments count: {len(message_to_process.attachments)}")
                    print(f"-> Process Embeds count: {len(message_to_process.embeds)}")

                    # Handle referenced/replied messages
                    if hasattr(message_to_process, 'reference') and message_to_process.reference and message_to_process.reference.message_id:
                        ref_channel = await self._get_or_fetch_channel(message_to_process.reference.channel_id)
                        if ref_channel:
                            try:
                                async for hist_msg in ref_channel.history(limit=10, around=discord.Object(id=message_to_process.reference.message_id)):
                                    if hist_msg.id == message_to_process.reference.message_id:
                                        message_to_process = hist_msg
                                        print("-> Swapped to referenced original message!")
                                        break
                            except Exception as e:
                                print(f"-> Could not fetch reply reference history: {e}")

                    # Get Destination Channel
                    destination_channel = await self._get_or_fetch_channel(destination_channel_id)
                    if not destination_channel:
                        print(f"-> Error: Destination channel {destination_channel_id} not found/accessible.")
                        return

                    forwarded_any = False

                    # 1. Forward Text
                    if message_to_process.content and message_to_process.content.strip():
                        await destination_channel.send(message_to_process.content)
                        print("-> Forwarded text content.")
                        forwarded_any = True

                    # 2. Forward File Attachments
                    if message_to_process.attachments:
                        for attachment in message_to_process.attachments:
                            await destination_channel.send(attachment.url)
                            print(f"-> Forwarded attachment: {attachment.url}")
                            forwarded_any = True

                    # 3. Forward Embed Images / Thumbnails
                    if message_to_process.embeds:
                        for idx, embed in enumerate(message_to_process.embeds):
                            image_url = None

                            if embed.image and (embed.image.url or embed.image.proxy_url):
                                image_url = embed.image.url or embed.image.proxy_url
                            elif embed.thumbnail and (embed.thumbnail.url or embed.thumbnail.proxy_url):
                                image_url = embed.thumbnail.url or embed.thumbnail.proxy_url
                            elif embed.url:
                                image_url = embed.url

                            if image_url:
                                print(f"-> Forwarding embed media URL: {image_url}")
                                await destination_channel.send(image_url)
                                forwarded_any = True
                            else:
                                print(f"-> Embed #{idx+1} present, but no direct image URL found.")

                    if not forwarded_any:
                        print("-> Unable to extract content or media from fetched message.")

                except Exception as e:
                    import traceback
                    print(f"-> Error processing message: {str(e)}")
                    print(traceback.format_exc())

        @self.client.event
        async def on_command(ctx):
            """Called whenever a command is executed"""
            print(f"Command used - {ctx.command.name}")

    def _setup_commands(self):
        @self.client.command()
        async def test(ctx):
            """Test command to verify bot functionality"""
            try:
                print(f"Starting test command execution in channel: {ctx.channel.name}")

                try:
                    await ctx.message.delete()
                    print("Successfully deleted command message")
                except Exception as e:
                    print(f"Error deleting message: {str(e)}")

                try:
                    await ctx.send("Hello World!")
                    print("Successfully sent response message")
                except Exception as e:
                    print(f"Error sending response: {str(e)}")

            except Exception as e:
                print(f"Overall command error: {str(e)}")

    def run(self):
        """
        Start the bot using the token from config.
        This method blocks until the bot is shut down.
        """
        try:
            self.client.run(self.token)
        except discord.LoginFailure as e:
            raise ValueError(f"Invalid token in config.json: {str(e)}")
        except Exception as e:
            raise Exception(f"Failed to start bot: {str(e)}")
        finally:
            print("Bot shutting down")

