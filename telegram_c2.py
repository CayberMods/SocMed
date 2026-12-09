import os
import sys
import json
import yaml
import time
import asyncio
import threading
import tempfile
import subprocess
import re
import signal
import traceback
import shutil
from datetime import datetime
from typing import Dict, List, Optional, Any
from urllib.parse import urlparse
from pathlib import Path

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, InputFile
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    filters,
    ContextTypes,
)
from telegram.error import TimedOut, NetworkError, RetryAfter, TelegramError

from colorama import init, Fore, Style, Back

from modular import rich_ui as ui

init(autoreset=True)

class TelegramC2Controller:
    def __init__(self, config_path: str):
        self.config_path = config_path
        self.config = self.load_config()
        self.scan_thread = None
        self.scan_running = False
        self.scan_stop_requested = False
        self.scan_results = []
        self.scan_stats = {}
        self.total_domains = 0
        self.scan_start_time = 0
        self.scan_complete = False
        self.application = None
        self.current_domain = None
        self.subfinder_running = False
        self.subfinder_stop_requested = False
        self.subfinder_recursive = True
        self.bot = None
        self.loop = None
        self.scanner = None
        self.retry_count = 0
        self.max_retries = 3
        
        self.telegram_config = self.config.get('telegram', {})
        self.bot_token = self.telegram_config.get('bot_token')
        self.chat_id = self.telegram_config.get('chat_id')
        self.allowed_users = self.telegram_config.get('allowed_users', [])
        
        self.domains = []
        self.selected_platforms = []
        self.output_file = "url_results.txt"
        
        self.icon_path = "img/icon.png"
        self.subfinder_progress = 0
        self.subfinder_total = 0
        self.subfinder_process = None
        
        self.user_data_dir = "user_data"
        self.current_chat_id = None
        
        self.commands = {
            'start': self.cmd_start,
            'help': self.cmd_help,
            'scan': self.cmd_scan,
            'status': self.cmd_status,
            'stop': self.cmd_stop,
            'history': self.cmd_history,
            'export': self.cmd_export,
            'config': self.cmd_config,
            'domains': self.cmd_domains,
            'broken': self.cmd_broken,
            'clear': self.cmd_clear,
            'subfinder': self.cmd_subfinder,
            'load': self.cmd_load,
            'saved': self.cmd_saved,
            'delete': self.cmd_delete,
        }
        
        self.loading_stop = False
        self._loop = None
        self.last_error_time = 0
        self.error_count = 0
        
        os.makedirs(self.user_data_dir, exist_ok=True)
    
    def load_config(self) -> Dict:
        try:
            with open(self.config_path, 'r', encoding='utf-8') as f:
                return yaml.safe_load(f) or {}
        except Exception as e:
            print(f"{Fore.RED}[ERR] Failed to load config: {e}{Style.RESET_ALL}")
            return {}
    
    def get_user_dir(self, chat_id: int) -> str:
        user_dir = os.path.join(self.user_data_dir, str(chat_id))
        os.makedirs(user_dir, exist_ok=True)
        os.makedirs(os.path.join(user_dir, "domains"), exist_ok=True)
        os.makedirs(os.path.join(user_dir, "results"), exist_ok=True)
        os.makedirs(os.path.join(user_dir, "subdomains"), exist_ok=True)
        return user_dir
    
    def save_domains_to_user(self, chat_id: int, domains: List[str], filename: str = None) -> str:
        user_dir = self.get_user_dir(chat_id)
        domain_dir = os.path.join(user_dir, "domains")
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"domains_{timestamp}.txt"
        elif filename == "domains.txt":
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"domains_{timestamp}.txt"
        filepath = os.path.join(domain_dir, filename)
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write('\n'.join(domains))
        return filepath
    
    def save_subdomains_to_user(self, chat_id: int, domain: str, subdomains: List[str]) -> str:
        user_dir = self.get_user_dir(chat_id)
        subdomain_dir = os.path.join(user_dir, "subdomains")
        clean_domain = domain.replace('.', '_').replace('/', '_')
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filepath = os.path.join(subdomain_dir, f"{clean_domain}_{timestamp}.txt")
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write('\n'.join(subdomains))
        latest_path = os.path.join(subdomain_dir, f"{clean_domain}_latest.txt")
        with open(latest_path, 'w', encoding='utf-8') as f:
            f.write('\n'.join(subdomains))
        return filepath
    
    def load_domains_from_user(self, chat_id: int, filename: str = None) -> List[str]:
        user_dir = self.get_user_dir(chat_id)
        domain_dir = os.path.join(user_dir, "domains")
        if filename:
            filepath = os.path.join(domain_dir, filename)
            if os.path.exists(filepath):
                with open(filepath, 'r', encoding='utf-8') as f:
                    return [line.strip() for line in f if line.strip()]
            return []
        domain_files = [f for f in os.listdir(domain_dir) if f.endswith('.txt')]
        if not domain_files:
            return []
        domain_files.sort(key=lambda x: os.path.getmtime(os.path.join(domain_dir, x)), reverse=True)
        latest_file = domain_files[0]
        filepath = os.path.join(domain_dir, latest_file)
        with open(filepath, 'r', encoding='utf-8') as f:
            return [line.strip() for line in f if line.strip()]
    
    def load_subdomains_from_user(self, chat_id: int, domain: str = None) -> List[str]:
        user_dir = self.get_user_dir(chat_id)
        subdomain_dir = os.path.join(user_dir, "subdomains")
        if domain:
            clean_domain = domain.replace('.', '_').replace('/', '_')
            latest_path = os.path.join(subdomain_dir, f"{clean_domain}_latest.txt")
            if os.path.exists(latest_path):
                with open(latest_path, 'r', encoding='utf-8') as f:
                    return [line.strip() for line in f if line.strip()]
            return []
        subdomain_files = [f for f in os.listdir(subdomain_dir) if f.endswith('.txt')]
        if not subdomain_files:
            return []
        subdomain_files.sort(key=lambda x: os.path.getmtime(os.path.join(subdomain_dir, x)), reverse=True)
        all_subdomains = []
        for file in subdomain_files[:5]:
            filepath = os.path.join(subdomain_dir, file)
            with open(filepath, 'r', encoding='utf-8') as f:
                all_subdomains.extend([line.strip() for line in f if line.strip()])
        return list(set(all_subdomains))
    
    def get_user_files(self, chat_id: int) -> Dict:
        user_dir = self.get_user_dir(chat_id)
        files_info = {'domains': [], 'subdomains': [], 'results': []}
        domain_dir = os.path.join(user_dir, "domains")
        if os.path.exists(domain_dir):
            files_info['domains'] = [f for f in os.listdir(domain_dir) if f.endswith('.txt')]
        subdomain_dir = os.path.join(user_dir, "subdomains")
        if os.path.exists(subdomain_dir):
            files_info['subdomains'] = [f for f in os.listdir(subdomain_dir) if f.endswith('.txt')]
        result_dir = os.path.join(user_dir, "results")
        if os.path.exists(result_dir):
            files_info['results'] = [f for f in os.listdir(result_dir) if f.endswith(('.txt', '.csv', '.json'))]
        return files_info
    
    def format_file_size(self, size: int) -> str:
        if size < 1024:
            return f"{size} B"
        elif size < 1024 * 1024:
            return f"{size/1024:.1f} KB"
        else:
            return f"{size/(1024*1024):.1f} MB"
    
    def clear_user_domains_and_subdomains(self, chat_id: int) -> Dict:
        user_dir = self.get_user_dir(chat_id)
        deleted_count = {'domains': 0, 'subdomains': 0}
        domain_dir = os.path.join(user_dir, "domains")
        if os.path.exists(domain_dir):
            for file in os.listdir(domain_dir):
                filepath = os.path.join(domain_dir, file)
                if os.path.isfile(filepath):
                    os.remove(filepath)
                    deleted_count['domains'] += 1
        subdomain_dir = os.path.join(user_dir, "subdomains")
        if os.path.exists(subdomain_dir):
            for file in os.listdir(subdomain_dir):
                filepath = os.path.join(subdomain_dir, file)
                if os.path.isfile(filepath):
                    os.remove(filepath)
                    deleted_count['subdomains'] += 1
        return deleted_count
    
    def clear_user_results(self, chat_id: int) -> int:
        user_dir = self.get_user_dir(chat_id)
        result_dir = os.path.join(user_dir, "results")
        deleted_count = 0
        if os.path.exists(result_dir):
            for file in os.listdir(result_dir):
                filepath = os.path.join(result_dir, file)
                if os.path.isfile(filepath):
                    os.remove(filepath)
                    deleted_count += 1
        return deleted_count
    
    def is_authorized(self, user_id: int) -> bool:
        if not self.allowed_users:
            return True
        return user_id in self.allowed_users or str(user_id) in self.allowed_users
    
    def get_loading_animation(self, progress: int, total: int) -> str:
        if total == 0:
            return "⬜⬜⬜⬜⬜⬜⬜⬜⬜⬜ 0%"
        percent = int((progress / total) * 100) if total > 0 else 0
        filled = int(percent / 10)
        empty = 10 - filled
        bar = "█" * filled + "░" * empty
        return f"{bar} {percent}%"
    
    def extract_domain_from_url(self, url: str) -> Optional[str]:
        try:
            url = url.strip()
            domain_pattern = re.compile(r'^[a-z0-9][a-z0-9\.\-]+\.[a-z]{2,}$', re.IGNORECASE)
            if url.startswith(('http://', 'https://')):
                parsed = urlparse(url)
                domain = parsed.hostname
                if domain:
                    domain = domain.lower()
                    if domain_pattern.match(domain):
                        return domain
                return None
            if domain_pattern.match(url):
                return url.lower()
            return None
        except:
            return None
    
    def is_valid_domain_or_url(self, text: str) -> bool:
        return self.extract_domain_from_url(text) is not None
    
    async def safe_send_photo(self, chat_id, caption: str, reply_markup=None, retry=True):
        try:
            await self.send_photo(chat_id, caption, reply_markup)
            self.retry_count = 0
            return True
        except (TimedOut, NetworkError, RetryAfter) as e:
            if retry and self.retry_count < self.max_retries:
                self.retry_count += 1
                wait_time = 3 * self.retry_count
                await asyncio.sleep(wait_time)
                return await self.safe_send_photo(chat_id, caption, reply_markup, retry=True)
            else:
                error_msg = f"⚠️ *Failed to send photo*\n\n`{str(e)[:100]}...`"
                await self.safe_send_message(chat_id, error_msg, retry=False)
                return False
        except Exception as e:
            print(f"[ERR] Send photo: {e}")
            return False
    
    async def safe_send_message(self, chat_id, message: str, parse_mode='Markdown', reply_markup=None, retry=True):
        try:
            await self.send_message(chat_id, message, parse_mode, reply_markup)
            self.retry_count = 0
            return True
        except (TimedOut, NetworkError, RetryAfter) as e:
            if retry and self.retry_count < self.max_retries:
                self.retry_count += 1
                wait_time = 3 * self.retry_count
                await asyncio.sleep(wait_time)
                return await self.safe_send_message(chat_id, message, parse_mode, reply_markup, retry=True)
            else:
                print(f"[ERR] Failed to send message after retries: {e}")
                return False
        except Exception as e:
            print(f"[ERR] Send message: {e}")
            return False
    
    async def safe_send_document(self, chat_id, filepath: str, caption: str = "", retry=True):
        try:
            await self.send_document(chat_id, filepath, caption)
            self.retry_count = 0
            return True
        except (TimedOut, NetworkError, RetryAfter) as e:
            if retry and self.retry_count < self.max_retries:
                self.retry_count += 1
                wait_time = 5 * self.retry_count
                await asyncio.sleep(wait_time)
                return await self.safe_send_document(chat_id, filepath, caption, retry=True)
            else:
                await self.safe_send_message(chat_id, f"⚠️ Failed to send document: {str(e)[:100]}")
                return False
        except Exception as e:
            print(f"[ERR] Send document: {e}")
            return False
    
    def send_photo_sync(self, chat_id, caption: str, reply_markup=None):
        try:
            if self.application and self.loop:
                coro = self.safe_send_photo(chat_id, caption, reply_markup)
                future = asyncio.run_coroutine_threadsafe(coro, self.loop)
                return future.result(timeout=60)
            else:
                print("[WARN] No application or loop available")
                return False
        except Exception as e:
            print(f"[ERR] Send photo sync: {e}")
            return False
    
    def send_message_sync(self, chat_id, message: str, parse_mode='Markdown', reply_markup=None):
        try:
            if self.application and self.loop:
                coro = self.safe_send_message(chat_id, message, parse_mode, reply_markup)
                future = asyncio.run_coroutine_threadsafe(coro, self.loop)
                return future.result(timeout=60)
            else:
                print("[WARN] No application or loop available")
                return False
        except Exception as e:
            print(f"[ERR] Send message: {e}")
            return False
    
    def send_document_sync(self, chat_id, filepath: str, caption: str = ""):
        try:
            if self.application and self.loop:
                coro = self.safe_send_document(chat_id, filepath, caption)
                future = asyncio.run_coroutine_threadsafe(coro, self.loop)
                return future.result(timeout=120)
            else:
                print("[WARN] No application or loop available")
                return False
        except Exception as e:
            print(f"[ERR] Send document: {e}")
            return False
    
    async def send_photo(self, chat_id, caption: str, reply_markup=None):
        try:
            if os.path.exists(self.icon_path):
                if self.application:
                    with open(self.icon_path, 'rb') as photo:
                        await self.application.bot.send_photo(
                            chat_id=chat_id,
                            photo=InputFile(photo),
                            caption=caption,
                            parse_mode='Markdown',
                            reply_markup=reply_markup
                        )
                elif self.bot:
                    with open(self.icon_path, 'rb') as photo:
                        await self.bot.send_photo(
                            chat_id=chat_id,
                            photo=InputFile(photo),
                            caption=caption,
                            parse_mode='Markdown',
                            reply_markup=reply_markup
                        )
            else:
                await self.send_message(chat_id, caption, reply_markup=reply_markup)
        except Exception as e:
            print(f"[ERR] Send photo: {e}")
            await self.send_message(chat_id, caption, reply_markup=reply_markup)
    
    async def send_message(self, chat_id, message: str, parse_mode='Markdown', reply_markup=None):
        try:
            if self.application:
                await self.application.bot.send_message(
                    chat_id=chat_id,
                    text=message,
                    parse_mode=parse_mode,
                    reply_markup=reply_markup
                )
            elif self.bot:
                await self.bot.send_message(
                    chat_id=chat_id,
                    text=message,
                    parse_mode=parse_mode,
                    reply_markup=reply_markup
                )
        except Exception as e:
            print(f"[ERR] Failed to send message: {e}")
    
    async def send_document(self, chat_id, filepath: str, caption: str = ""):
        try:
            if self.application:
                with open(filepath, 'rb') as f:
                    await self.application.bot.send_document(
                        chat_id=chat_id,
                        document=f,
                        filename=os.path.basename(filepath),
                        caption=caption
                    )
            elif self.bot:
                with open(filepath, 'rb') as f:
                    await self.bot.send_document(
                        chat_id=chat_id,
                        document=f,
                        filename=os.path.basename(filepath),
                        caption=caption
                    )
        except Exception as e:
            print(f"[ERR] Failed to send document: {e}")
    
    async def cmd_load(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        try:
            chat_id = update.effective_chat.id
            self.bot = context.bot
            self.application = context.application
            self.loop = asyncio.get_event_loop()
            self.current_chat_id = chat_id
            if not self.is_authorized(update.effective_user.id):
                await self.safe_send_message(chat_id, "⛔ Access Denied, Contact Owner for permission: @CayberModsPy")
                return
            args = context.args
            if args:
                filename = args[0]
                domains = self.load_domains_from_user(chat_id, filename)
                if domains:
                    self.domains = domains
                    keyboard = [
                        [InlineKeyboardButton("🚀 Start Scan", callback_data='scan_start')],
                        [InlineKeyboardButton("📋 Show Domains", callback_data='domains')],
                        [InlineKeyboardButton("🔙 Menu", callback_data='back_start')]
                    ]
                    reply_markup = InlineKeyboardMarkup(keyboard)
                    await self.safe_send_photo(
                        chat_id,
                        f"✅ Loaded {len(domains)} domains from `{filename}`",
                        reply_markup
                    )
                else:
                    await self.safe_send_message(chat_id, f"❌ No domains found in `{filename}`")
                return
            files_info = self.get_user_files(chat_id)
            if not files_info['domains']:
                await self.safe_send_message(
                    chat_id,
                    "📁 *No saved domains found*\n\nUse /subfinder to scan domains or upload a file."
                )
                return
            keyboard = []
            for file in files_info['domains'][:10]:
                keyboard.append([InlineKeyboardButton(f"📄 {file}", callback_data=f'load_domain_{file}')])
            keyboard.append([InlineKeyboardButton("🔙 Back", callback_data='back_start')])
            reply_markup = InlineKeyboardMarkup(keyboard)
            await self.safe_send_photo(
                chat_id,
                f"📁 *Saved Domain Files*\n\nSelect a file to load:",
                reply_markup
            )
        except Exception as e:
            error_msg = f"❌ *Error*\n\n```\n{str(e)[:200]}\n```"
            await self.safe_send_message(update.effective_chat.id, error_msg)
            print(f"[ERR] cmd_load: {traceback.format_exc()}")
    
    async def cmd_saved(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        try:
            chat_id = update.effective_chat.id
            self.bot = context.bot
            self.application = context.application
            self.loop = asyncio.get_event_loop()
            self.current_chat_id = chat_id
            if not self.is_authorized(update.effective_user.id):
                await self.safe_send_message(chat_id, "⛔ Access Denied, Contact Owner for permission: @CayberModsPy")
                return
            files_info = self.get_user_files(chat_id)
            message = "📁 *Your Saved Files*\n\n"
            if files_info['domains']:
                message += "*Domains:*\n"
                for file in files_info['domains'][:5]:
                    filepath = os.path.join(self.get_user_dir(chat_id), "domains", file)
                    size = os.path.getsize(filepath) if os.path.exists(filepath) else 0
                    message += f"• `{file}` ({self.format_file_size(size)})\n"
                if len(files_info['domains']) > 5:
                    message += f"  ... and {len(files_info['domains'])-5} more\n"
                message += "\n"
            if files_info['subdomains']:
                message += "*Subdomains:*\n"
                for file in files_info['subdomains'][:5]:
                    filepath = os.path.join(self.get_user_dir(chat_id), "subdomains", file)
                    size = os.path.getsize(filepath) if os.path.exists(filepath) else 0
                    message += f"• `{file}` ({self.format_file_size(size)})\n"
                if len(files_info['subdomains']) > 5:
                    message += f"  ... and {len(files_info['subdomains'])-5} more\n"
                message += "\n"
            if files_info['results']:
                message += "*Results:*\n"
                for file in files_info['results'][:5]:
                    filepath = os.path.join(self.get_user_dir(chat_id), "results", file)
                    size = os.path.getsize(filepath) if os.path.exists(filepath) else 0
                    message += f"• `{file}` ({self.format_file_size(size)})\n"
                if len(files_info['results']) > 5:
                    message += f"  ... and {len(files_info['results'])-5} more\n"
                message += "\n"
            if not any(files_info.values()):
                message = "📁 *No saved files found*\n\nUse /subfinder or upload a file to save data."
            keyboard = [
                [InlineKeyboardButton("📤 Load Domains", callback_data='load_menu')],
                [InlineKeyboardButton("🗑️ Clear Domains & Subdomains", callback_data='clear_domains_subdomains')],
                [InlineKeyboardButton("🗑️ Clear All Data", callback_data='clear_all_user_data')],
                [InlineKeyboardButton("🔙 Menu", callback_data='back_start')]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            await self.safe_send_photo(chat_id, message, reply_markup)
        except Exception as e:
            error_msg = f"❌ *Error*\n\n```\n{str(e)[:200]}\n```"
            await self.safe_send_message(update.effective_chat.id, error_msg)
            print(f"[ERR] cmd_saved: {traceback.format_exc()}")
    
    async def cmd_delete(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        try:
            chat_id = update.effective_chat.id
            self.bot = context.bot
            self.application = context.application
            self.loop = asyncio.get_event_loop()
            self.current_chat_id = chat_id
            if not self.is_authorized(update.effective_user.id):
                await self.safe_send_message(chat_id, "⛔ Access Denied, Contact Owner for permission: @CayberModsPy")
                return
            args = context.args
            if not args:
                await self.safe_send_message(
                    chat_id,
                    "❌ Please specify a filename to delete\n\nUsage: `/delete filename.txt`\nUse `/saved` to see all files"
                )
                return
            filename = args[0]
            user_dir = self.get_user_dir(chat_id)
            deleted = False
            for subdir in ['domains', 'subdomains', 'results']:
                filepath = os.path.join(user_dir, subdir, filename)
                if os.path.exists(filepath):
                    os.remove(filepath)
                    deleted = True
                    await self.safe_send_message(chat_id, f"✅ Deleted `{filename}`")
                    break
            if not deleted:
                await self.safe_send_message(chat_id, f"❌ File `{filename}` not found")
        except Exception as e:
            error_msg = f"❌ *Error*\n\n```\n{str(e)[:200]}\n```"
            await self.safe_send_message(update.effective_chat.id, error_msg)
            print(f"[ERR] cmd_delete: {traceback.format_exc()}")
    
    async def cmd_start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        try:
            user_id = update.effective_user.id
            chat_id = update.effective_chat.id
            self.bot = context.bot
            self.application = context.application
            self.loop = asyncio.get_event_loop()
            self.current_chat_id = chat_id
            if not self.is_authorized(user_id):
                await self.safe_send_message(chat_id, "⛔ *Access Denied*")
                return
            if not self.domains:
                user_domains = self.load_domains_from_user(chat_id)
                if user_domains:
                    self.domains = user_domains
            recursive_status = "✅ ON" if self.subfinder_recursive else "❌ OFF"
            files_info = self.get_user_files(chat_id)
            has_saved = any(files_info.values())
            keyboard = [
                [InlineKeyboardButton("🔍 Start Scan", callback_data='scan_start')],
                [InlineKeyboardButton("📊 Status", callback_data='status')],
                [InlineKeyboardButton("📋 History", callback_data='history')],
                [InlineKeyboardButton("📁 Domains", callback_data='domains')],
                [InlineKeyboardButton("📤 Upload File", callback_data='upload_file')],
                [InlineKeyboardButton("🌐 Subfinder", callback_data='subfinder_menu')],
                [InlineKeyboardButton(f"🔄 Recursive: {recursive_status}", callback_data='toggle_recursive')],
                [InlineKeyboardButton("📂 Saved Files", callback_data='saved_files')],
                [InlineKeyboardButton("⚙️ Config", callback_data='config')],
                [InlineKeyboardButton("ℹ️ Help", callback_data='help')],
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            status_icon = "🟢 Running" if self.scan_running else "💚 Online"
            caption = (
                f"*SocMed V2 Telegram Mode*\n\n"
                f"`SocMed helps security professionals identify broken social media links that can be hijacked by attackers. Scan websites, find Instagram, Twitter, Telegram, YouTube, TikTok, and more.`\n\n"
                f"Welcome {update.effective_user.first_name}!\n"
                f"Status: {status_icon}\n"
                f"Domains: {len(self.domains)}\n"
                f"Platforms: {', '.join(self.selected_platforms) if self.selected_platforms else 'Not set'}\n"
                f"Recursive: {recursive_status}\n"
             #   f"Saved Files: {'✅' if has_saved else '❌'}\n\n"
                f"```Owner\nCayberMods (2026)```\n\n"
                f"If there is an error, contact the owner: @CayberModsPy"
            )
            await self.safe_send_photo(chat_id, caption, reply_markup)
        except Exception as e:
            error_msg = f"❌ *Error in start*\n\n```\n{str(e)[:200]}\n```"
            await self.safe_send_message(update.effective_chat.id, error_msg)
            print(f"[ERR] cmd_start: {traceback.format_exc()}")
    
    async def cmd_help(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        try:
            chat_id = update.effective_chat.id
            self.bot = context.bot
            self.application = context.application
            self.loop = asyncio.get_event_loop()
            self.current_chat_id = chat_id
            recursive_status = "✅ ON" if self.subfinder_recursive else "❌ OFF"
            keyboard = [
                [InlineKeyboardButton("🔍 Start Scan", callback_data='scan_start')],
                [InlineKeyboardButton("🌐 Subfinder", callback_data='subfinder_menu')],
                [InlineKeyboardButton(f"🔄 Recursive: {recursive_status}", callback_data='toggle_recursive')],
                [InlineKeyboardButton("📤 Upload File", callback_data='upload_file')],
                [InlineKeyboardButton("📊 Status", callback_data='status')],
                [InlineKeyboardButton("📋 History", callback_data='history')],
                [InlineKeyboardButton("📁 Domains", callback_data='domains')],
                [InlineKeyboardButton("📤 Export", callback_data='export_start')],
                [InlineKeyboardButton("🔍 Broken Links", callback_data='broken')],
                [InlineKeyboardButton("🗑️ Clear Domains", callback_data='clear_domains')],
                [InlineKeyboardButton("📂 Saved Files", callback_data='saved_files')],
                [InlineKeyboardButton("🔙 Back", callback_data='back_start')]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            caption = (
                "*SocMed V2 Bot Commands*\n\n"
                "🔹 *Basic Commands:*\n"
                "/start - Main menu\n"
                "/help - Show this menu\n"
                "/scan - Start scan\n"
                "/status - Check status\n"
                "/stop - Stop scan\n"
                "/clear - Clear domains\n\n"
                "🔹 *Domain Management:*\n"
                "/domains - Show domains\n"
                "/subfinder - Run subfinder\n"
                "/subfinder recursive - Toggle recursive mode\n\n"
                "🔹 *File Management (NEW):*\n"
                "/load - Load saved domains\n"
                "/saved - Show all saved files\n"
                "/delete - Delete a saved file\n\n"
                "🔹 *Results:*\n"
                "/export - Export results\n"
                "/history - View history\n"
                "/broken - Broken links\n\n"
                "🔹 *Tips:*\n"
                "• Send a .txt file to load domains\n"
                "• Send a domain to run subfinder automatically\n"
                f"• Recursive mode: {recursive_status}\n"
                "• All data is saved per user (Chat ID)\n"
                "• Use /saved to see your saved files"
            )
            await self.safe_send_photo(chat_id, caption, reply_markup)
        except Exception as e:
            error_msg = f"❌ *Error in help*\n\n```\n{str(e)[:200]}\n```"
            await self.safe_send_message(update.effective_chat.id, error_msg)
            print(f"[ERR] cmd_help: {traceback.format_exc()}")
    
    async def cmd_scan(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        try:
            user_id = update.effective_user.id
            chat_id = update.effective_chat.id
            self.bot = context.bot
            self.application = context.application
            self.loop = asyncio.get_event_loop()
            if not self.is_authorized(user_id):
                await self.safe_send_message(chat_id, "⛔ Access Denied, Contact Owner for permission: @CayberModsPy, Contact Owner for permission: @CayberModsPy")
                return
            if self.scan_running:
                await self.safe_send_message(chat_id, "⚠️ Scan already running! (Use the /stop command to stop a task.)")
                return
            if not self.domains:
                keyboard = [
                    [InlineKeyboardButton("📤 Upload Domain File", callback_data='upload_file')],
                    [InlineKeyboardButton("🌐 Run Subfinder", callback_data='subfinder_menu')],
                    [InlineKeyboardButton("🔙 Back", callback_data='back_start')]
                ]
                reply_markup = InlineKeyboardMarkup(keyboard)
                await self.safe_send_photo(
                    chat_id,
                    "❌ No domains loaded!\nUpload a .txt file or use Subfinder.",
                    reply_markup
                )
                return
            args = context.args
            if args:
                if args[0].lower() == 'all':
                    self.selected_platforms = ['all']
                else:
                    self.selected_platforms = [p.lower() for p in args]
            else:
                if not self.selected_platforms:
                    await self.show_platform_selection(update, context)
                    return
            await self.start_scan(update, context)
        except Exception as e:
            error_msg = f"❌ *Error in scan*\n\n```\n{str(e)[:200]}\n```"
            await self.safe_send_message(update.effective_chat.id, error_msg)
            print(f"[ERR] cmd_scan: {traceback.format_exc()}")
    
    async def show_platform_selection(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        try:
            chat_id = update.effective_chat.id
            self.bot = context.bot
            self.application = context.application
            self.loop = asyncio.get_event_loop()
            keyboard = [
                [InlineKeyboardButton("✅ All Platforms", callback_data='platform_all')],
                [InlineKeyboardButton("📸 Instagram", callback_data='platform_instagram')],
                [InlineKeyboardButton("✈️ Telegram", callback_data='platform_telegram')],
                [InlineKeyboardButton("▶️ YouTube", callback_data='platform_youtube')],
                [InlineKeyboardButton("🎵 TikTok", callback_data='platform_tiktok')],
                [InlineKeyboardButton("🐦 Twitter", callback_data='platform_twitter')],
                [InlineKeyboardButton("📘 Facebook", callback_data='platform_facebook')],
                [InlineKeyboardButton("💼 LinkedIn", callback_data='platform_linkedin')],
                [InlineKeyboardButton("🐙 GitHub", callback_data='platform_github')],
                [InlineKeyboardButton("▶️ Reddit", callback_data='platform_reddit')],
                [InlineKeyboardButton("🎮 Discord", callback_data='platform_discord')],
                [InlineKeyboardButton("🎵 Spotify", callback_data='platform_spotify')],
                [InlineKeyboardButton("📝 Medium", callback_data='platform_medium')],
                [InlineKeyboardButton("🎮 Twitch", callback_data='platform_twitch')],
                [InlineKeyboardButton("🚀 Start Scan", callback_data='platform_start')],
                [InlineKeyboardButton("🔙 Back", callback_data='back_start')]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            selected = ', '.join(self.selected_platforms) if self.selected_platforms else 'None'
            await self.safe_send_photo(
                chat_id,
                f"🎯 *Select Platforms*\nSelected: {selected}\nClick 'Start Scan' to begin.",
                reply_markup
            )
        except Exception as e:
            error_msg = f"❌ *Error*\n\n```\n{str(e)[:200]}\n```"
            await self.safe_send_message(update.effective_chat.id, error_msg)
            print(f"[ERR] show_platform_selection: {traceback.format_exc()}")
    
    async def cmd_status(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        try:
            chat_id = update.effective_chat.id
            self.bot = context.bot
            self.application = context.application
            self.loop = asyncio.get_event_loop()
            keyboard = [
                [InlineKeyboardButton("🔄 Refresh", callback_data='status')],
                [InlineKeyboardButton("🔙 Back", callback_data='back_start')]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            if self.scan_running:
                elapsed = time.time() - self.scan_start_time
                elapsed_str = self.format_time(elapsed)
                status_text = f"🔄 *Scanning...*\n"
                status_text += f"⏱️ Time: {elapsed_str}\n"
                status_text += f"📊 Progress: {len(self.scan_results)}/{self.total_domains}\n"
                if self.scan_stop_requested:
                    status_text += f"⚠️ *Stop requested...*\n"
                if self.scan_stats:
                    status_text += "\n*Found:*\n"
                    for platform, count in self.scan_stats.items():
                        if platform != 'total':
                            status_text += f"• {platform}: {count}\n"
                await self.safe_send_photo(chat_id, status_text, reply_markup)
            elif self.subfinder_running:
                loading = self.get_loading_animation(self.subfinder_progress, self.subfinder_total if self.subfinder_total > 0 else 1)
                status_text = f"🌐 *Subfinder Running...*\n"
                status_text += f"Target: `{self.current_domain}`\n"
                status_text += f"Progress: {loading}\n"
                status_text += f"Found: {self.subfinder_progress} subdomains"
                if self.subfinder_stop_requested:
                    status_text += f"\n⚠️ *Stop requested...*"
                await self.safe_send_photo(chat_id, status_text, reply_markup)
            else:
                status_text = f"🟢 *Idle*\n"
                status_text += f"Domains: {len(self.domains)}\n"
                status_text += f"Platforms: {', '.join(self.selected_platforms) if self.selected_platforms else 'Not set'}\n"
                status_text += f"Recursive: {'✅ ON' if self.subfinder_recursive else '❌ OFF'}"
                if self.scan_results:
                    status_text += f"\nResults: {len(self.scan_results)}\n"
                    status_text += f"Links: {self.scan_stats.get('total', 0)}"
                await self.safe_send_photo(chat_id, status_text, reply_markup)
        except Exception as e:
            error_msg = f"❌ *Error*\n\n```\n{str(e)[:200]}\n```"
            await self.safe_send_message(update.effective_chat.id, error_msg)
            print(f"[ERR] cmd_status: {traceback.format_exc()}")
    
    async def cmd_stop(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        try:
            chat_id = update.effective_chat.id
            self.bot = context.bot
            self.application = context.application
            self.loop = asyncio.get_event_loop()
            if self.subfinder_running:
                self.subfinder_stop_requested = True
                self.subfinder_running = False
                self.loading_stop = True
                if self.subfinder_process:
                    try:
                        self.subfinder_process.terminate()
                        self.subfinder_process.kill()
                    except:
                        pass
                await self.safe_send_photo(chat_id, "🛑 *Subfinder stopped!*")
                return
            if self.scan_running:
                self.scan_stop_requested = True
                self.scan_running = False
                if self.scanner:
                    try:
                        self.scanner.scan_running = False
                    except:
                        pass
                await self.safe_send_photo(chat_id, "🛑 *Scan stopped!*\n\nResults so far have been saved.")
                return
            await self.safe_send_message(chat_id, "⚠️ No task is currently running.")
        except Exception as e:
            error_msg = f"❌ *Error*\n\n```\n{str(e)[:200]}\n```"
            await self.safe_send_message(update.effective_chat.id, error_msg)
            print(f"[ERR] cmd_stop: {traceback.format_exc()}")
    
    async def cmd_history(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        try:
            chat_id = update.effective_chat.id
            self.bot = context.bot
            self.application = context.application
            self.loop = asyncio.get_event_loop()
            try:
                import sqlite3
                db_path = "scans.db"
                conn = sqlite3.connect(db_path)
                cursor = conn.cursor()
                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS scans (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        timestamp TEXT,
                        domain TEXT,
                        status TEXT,
                        platform TEXT,
                        link TEXT,
                        server TEXT,
                        response_time REAL
                    )
                ''')
                conn.commit()
                cursor.execute('''
                    SELECT timestamp, domain, platform, link, status
                    FROM scans
                    ORDER BY id DESC
                    LIMIT 20
                ''')
                history = cursor.fetchall()
                conn.close()
            except:
                history = []
            keyboard = [
                [InlineKeyboardButton("🔙 Back", callback_data='back_start')]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            if not history:
                await self.safe_send_photo(chat_id, "📋 No history found.", reply_markup)
                return
            history_text = "📋 *Recent Scans*\n\n"
            for entry in history[:10]:
                timestamp, domain, platform, link, status = entry
                history_text += f"• {timestamp[:16]} | {platform} | {status}\n"
            if len(history) > 10:
                history_text += f"\n... and {len(history)-10} more"
            await self.safe_send_photo(chat_id, history_text, reply_markup)
        except Exception as e:
            error_msg = f"❌ *Error*\n\n```\n{str(e)[:200]}\n```"
            await self.safe_send_message(update.effective_chat.id, error_msg)
            print(f"[ERR] cmd_history: {traceback.format_exc()}")
    
    async def cmd_export(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        try:
            chat_id = update.effective_chat.id
            self.bot = context.bot
            self.application = context.application
            self.loop = asyncio.get_event_loop()
            if not self.scan_results:
                await self.safe_send_message(chat_id, "❌ No results to export.")
                return
            keyboard = [
                [InlineKeyboardButton("📄 TXT", callback_data='export_txt')],
                [InlineKeyboardButton("📊 CSV", callback_data='export_csv')],
                [InlineKeyboardButton("📋 JSON", callback_data='export_json')],
                [InlineKeyboardButton("❌ Cancel", callback_data='export_cancel')],
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            await self.safe_send_photo(
                chat_id,
                f"📤 *Export*\nFound {self.scan_stats.get('total', 0)} links\nChoose format:",
                reply_markup
            )
        except Exception as e:
            error_msg = f"❌ *Error*\n\n```\n{str(e)[:200]}\n```"
            await self.safe_send_message(update.effective_chat.id, error_msg)
            print(f"[ERR] cmd_export: {traceback.format_exc()}")
    
    async def cmd_config(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        try:
            chat_id = update.effective_chat.id
            self.bot = context.bot
            self.application = context.application
            self.loop = asyncio.get_event_loop()
            keyboard = [
                [InlineKeyboardButton("🔙 Back", callback_data='back_start')]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            config_text = "⚙️ *Config*\n\n"
            proxy = self.config.get('proxy', {})
            config_text += f"Proxy: {'Enabled' if proxy.get('enabled') else 'Disabled'}\n"
            rate_limit = self.config.get('rate_limit', {})
            if rate_limit.get('enabled'):
                config_text += f"Rate: {rate_limit.get('max_requests', 50)}/{rate_limit.get('time_window', 60)}s\n"
            config_text += f"Domains: {len(self.domains)}\n"
            config_text += f"Platforms: {', '.join(self.selected_platforms) if self.selected_platforms else 'Not set'}\n"
            config_text += f"Recursive: {'✅ ON' if self.subfinder_recursive else '❌ OFF'}"
            await self.safe_send_photo(chat_id, config_text, reply_markup)
        except Exception as e:
            error_msg = f"❌ *Error*\n\n```\n{str(e)[:200]}\n```"
            await self.safe_send_message(update.effective_chat.id, error_msg)
            print(f"[ERR] cmd_config: {traceback.format_exc()}")
    
    async def cmd_domains(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        try:
            chat_id = update.effective_chat.id
            self.bot = context.bot
            self.application = context.application
            self.loop = asyncio.get_event_loop()
            if not self.domains:
                keyboard = [
                    [InlineKeyboardButton("📤 Upload File", callback_data='upload_file')],
                    [InlineKeyboardButton("🌐 Run Subfinder", callback_data='subfinder_menu')],
                    [InlineKeyboardButton("🔙 Back", callback_data='back_start')]
                ]
                reply_markup = InlineKeyboardMarkup(keyboard)
                await self.safe_send_photo(chat_id, "❌ No domains loaded.", reply_markup)
                return
            domain_text = f"📁 *Domains* ({len(self.domains)})\n\n"
            for i, domain in enumerate(self.domains[:20], 1):
                domain_text += f"{i}. {domain}\n"
            if len(self.domains) > 20:
                domain_text += f"\n... and {len(self.domains)-20} more"
            keyboard = [
                [InlineKeyboardButton("📤 Upload New", callback_data='upload_file')],
                [InlineKeyboardButton("🌐 Run Subfinder", callback_data='subfinder_menu')],
                [InlineKeyboardButton("🗑️ Clear All", callback_data='clear_domains')],
                [InlineKeyboardButton("🔙 Back", callback_data='back_start')]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            if len(domain_text) > 4000:
                with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f:
                    f.write('\n'.join(self.domains))
                    temp_file = f.name
                await self.safe_send_document(chat_id, temp_file, "Domain List")
                os.unlink(temp_file)
                await self.safe_send_photo(chat_id, f"📁 Total: {len(self.domains)} domains", reply_markup)
            else:
                await self.safe_send_photo(chat_id, domain_text, reply_markup)
        except Exception as e:
            error_msg = f"❌ *Error*\n\n```\n{str(e)[:200]}\n```"
            await self.safe_send_message(update.effective_chat.id, error_msg)
            print(f"[ERR] cmd_domains: {traceback.format_exc()}")
    
    async def cmd_broken(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        try:
            chat_id = update.effective_chat.id
            self.bot = context.bot
            self.application = context.application
            self.loop = asyncio.get_event_loop()
            broken_file = "broken_links.txt"
            keyboard = [
                [InlineKeyboardButton("🔙 Back", callback_data='back_start')]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            if not os.path.exists(broken_file):
                await self.safe_send_photo(chat_id, "📋 No broken links found.", reply_markup)
                return
            await self.safe_send_document(chat_id, broken_file, "📋 Broken Links Report")
        except Exception as e:
            error_msg = f"❌ *Error*\n\n```\n{str(e)[:200]}\n```"
            await self.safe_send_message(update.effective_chat.id, error_msg)
            print(f"[ERR] cmd_broken: {traceback.format_exc()}")
    
    async def cmd_clear(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        try:
            chat_id = update.effective_chat.id
            self.bot = context.bot
            self.application = context.application
            self.loop = asyncio.get_event_loop()
            self.current_chat_id = chat_id
            if not self.is_authorized(update.effective_user.id):
                await self.safe_send_message(chat_id, "⛔ Access Denied, Contact Owner for permission: @CayberModsPy")
                return
            deleted = self.clear_user_domains_and_subdomains(chat_id)
            self.domains = []
            keyboard = [
                [InlineKeyboardButton("📤 Upload New", callback_data='upload_file')],
                [InlineKeyboardButton("📂 Saved Files", callback_data='saved_files')],
                [InlineKeyboardButton("🔙 Back", callback_data='back_start')]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            await self.safe_send_photo(
                chat_id,
                f"🗑️ *Domains & Subdomains Cleared!*\n\nDeleted {deleted['domains']} domain files and {deleted['subdomains']} subdomain files.",
                reply_markup
            )
        except Exception as e:
            error_msg = f"❌ *Error*\n\n```\n{str(e)[:200]}\n```"
            await self.safe_send_message(update.effective_chat.id, error_msg)
            print(f"[ERR] cmd_clear: {traceback.format_exc()}")
    
    async def cmd_subfinder(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        try:
            chat_id = update.effective_chat.id
            self.bot = context.bot
            self.application = context.application
            self.loop = asyncio.get_event_loop()
            args = context.args
            if args and args[0].lower() == 'recursive':
                self.subfinder_recursive = not self.subfinder_recursive
                status = "ON" if self.subfinder_recursive else "OFF"
                await self.safe_send_photo(
                    chat_id,
                    f"🔄 Recursive mode: *{status}*"
                )
                return
            await self.safe_send_photo(
                chat_id,
                "🌐 *Subfinder Tool*\n\n"
                "Send a domain to scan (e.g., example.com)\n"
                "Or use /subfinder <domain>\n\n"
                f"Recursive: {'✅ ON' if self.subfinder_recursive else '❌ OFF'}\n"
                "Use /subfinder recursive to toggle\n"
                "Results are saved to your personal folder\n"
            )
        except Exception as e:
            error_msg = f"❌ *Error*\n\n```\n{str(e)[:200]}\n```"
            await self.safe_send_message(update.effective_chat.id, error_msg)
            print(f"[ERR] cmd_subfinder: {traceback.format_exc()}")
    
    async def run_subfinder(self, chat_id, domain: str):
        try:
            if self.subfinder_running:
                await self.safe_send_photo(chat_id, "⚠️ Subfinder already running!")
                return
            if self.scan_running:
                await self.safe_send_photo(chat_id, "⚠️ Scan in progress! Wait until finished.")
                return
            clean_domain = self.extract_domain_from_url(domain)
            if not clean_domain:
                await self.safe_send_message(chat_id, f"❌ Invalid domain: `{domain}`")
                return
            self.current_domain = clean_domain
            self.subfinder_running = True
            self.subfinder_stop_requested = False
            self.subfinder_progress = 0
            self.subfinder_total = 0
            self.loading_stop = False
            keyboard = [
                [InlineKeyboardButton("📊 Status", callback_data='status')],
                [InlineKeyboardButton("🛑 Stop", callback_data='stop_subfinder')],
                [InlineKeyboardButton(f"🔄 Recursive: {'ON' if self.subfinder_recursive else 'OFF'}", callback_data='toggle_recursive')]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            await self.safe_send_photo(
                chat_id,
                f"🌐 *Subfinder Started*\n\n"
                f"Target: `{clean_domain}`\n"
                f"Recursive: {'✅ ON' if self.subfinder_recursive else '❌ OFF'}\n"
                f"⏳ Finding subdomains...\n\n"
                f"*Log:*",
                reply_markup=reply_markup
            )
            self.scan_thread = threading.Thread(
                target=self.run_subfinder_thread,
                args=(chat_id, clean_domain)
            )
            self.scan_thread.daemon = True
            self.scan_thread.start()
        except Exception as e:
            await self.safe_send_message(chat_id, f"❌ Failed to start subfinder: {str(e)}")
            self.subfinder_running = False
            print(f"[ERR] run_subfinder: {traceback.format_exc()}")
    
    def run_subfinder_thread(self, chat_id, domain: str):
        output_file = os.path.join(
            self.get_user_dir(chat_id),
            "subdomains",
            f"_run_{int(time.time())}.txt"
        )
        try:
            args = ["subfinder", "-d", domain, "-all", "-o", output_file]
            if self.subfinder_recursive:
                args.append("-recursive")
            self.send_message_sync(chat_id, f"🔍 Running: `{' '.join(args)}`")
            self.subfinder_process = subprocess.Popen(
                args,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1
            )
            found_domains = []
            self.subfinder_total = 0
            while True:
                if self.subfinder_stop_requested:
                    self.subfinder_process.terminate()
                    self.subfinder_process.kill()
                    break
                output = self.subfinder_process.stdout.readline()
                if output == '' and self.subfinder_process.poll() is not None:
                    break
                if output:
                    output = output.strip()
                    if output and not output.startswith('['):
                        found_domains.append(output)
                        self.subfinder_progress += 1
                        self.send_message_sync(
                            chat_id,
                            f"✅ Found: `{output}` ({self.subfinder_progress})"
                        )
            self.subfinder_process.wait()
            if self.subfinder_stop_requested:
                self.subfinder_running = False
                self.subfinder_stop_requested = False
                return
            if self.subfinder_process.returncode != 0 and self.subfinder_process.returncode != -15:
                error = self.subfinder_process.stderr.read()
                self.send_message_sync(
                    chat_id,
                    f"❌ Subfinder failed!\n```\n{error}\n```"
                )
                self.subfinder_running = False
                return
            if os.path.exists(output_file):
                with open(output_file, 'r') as f:
                    domains = [line.strip() for line in f if line.strip()]
                if domains:
                    self.save_subdomains_to_user(chat_id, domain, domains)
                    self.save_domains_to_user(chat_id, domains)
                    self.domains = domains
                    keyboard = [
                        [InlineKeyboardButton("🚀 Start Scan Now", callback_data='scan_start')],
                        [InlineKeyboardButton("📋 Show Domains", callback_data='domains')],
                        [InlineKeyboardButton("📂 Saved Files", callback_data='saved_files')],
                        [InlineKeyboardButton("🔙 Menu", callback_data='back_start')]
                    ]
                    reply_markup = InlineKeyboardMarkup(keyboard)
                    domain_list = '\n'.join([f"• {d}" for d in domains[:10]])
                    domain_list += f"\n\n... and {len(domains)-10} more" if len(domains) > 10 else ""
                    self.send_photo_sync(
                        chat_id,
                        f"✅ *Subfinder Complete!*\n\n"
                        f"Found {len(domains)} subdomains:\n\n{domain_list}\n\n"
                        f"📁 Saved to your personal folder\n"
                        f"Ready to scan!",
                        reply_markup
                    )
                    user_dir = self.get_user_dir(chat_id)
                    subdomain_dir = os.path.join(user_dir, "subdomains")
                    clean_domain = domain.replace('.', '_').replace('/', '_')
                    user_domain_file = os.path.join(subdomain_dir, f"{clean_domain}_latest.txt")
                    if os.path.exists(user_domain_file):
                        self.send_document_sync(chat_id, user_domain_file, "📁 Subdomain List")
                else:
                    self.send_photo_sync(chat_id, "❌ No subdomains found.")
            else:
                self.send_photo_sync(chat_id, "❌ No output file generated.")
            self.subfinder_running = False
            self.loading_stop = True
        except Exception as e:
            self.send_message_sync(
                chat_id,
                f"❌ Subfinder error!\n```\n{str(e)}\n```"
            )
            self.subfinder_running = False
            self.loading_stop = True
            print(f"[ERR] run_subfinder_thread: {traceback.format_exc()}")
        finally:
            if os.path.exists(output_file):
                try:
                    os.remove(output_file)
                except OSError:
                    pass
    
    async def start_scan(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        try:
            chat_id = update.effective_chat.id
            self.bot = context.bot
            self.application = context.application
            self.loop = asyncio.get_event_loop()
            if self.scan_running:
                await self.safe_send_message(chat_id, "⚠️ Scan already running!")
                return
            self.scan_running = True
            self.scan_stop_requested = False
            self.scan_start_time = time.time()
            self.scan_results = []
            self.scan_stats = {'total': 0}
            self.total_domains = len(self.domains)
            self.scan_complete = False
            keyboard = [
                [InlineKeyboardButton("📊 Status", callback_data='status')],
                [InlineKeyboardButton("🛑 Stop", callback_data='stop_scan')]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            await self.safe_send_photo(
                chat_id,
                f"🚀 *Scan Started!*\n"
                f"Domains: {len(self.domains)}\n"
                f"Platforms: {', '.join(self.selected_platforms) if self.selected_platforms else 'All'}\n\n"
                f"⏳ Scanning...",
                reply_markup
            )
            self.scan_thread = threading.Thread(
                target=self.run_scan,
                args=(chat_id,)
            )
            self.scan_thread.daemon = True
            self.scan_thread.start()
        except Exception as e:
            error_msg = f"❌ *Error starting scan*\n\n```\n{str(e)[:200]}\n```"
            await self.safe_send_message(update.effective_chat.id, error_msg)
            self.scan_running = False
            print(f"[ERR] start_scan: {traceback.format_exc()}")
    
    def run_scan(self, chat_id):
        try:
            if self.scan_stop_requested:
                self.scan_running = False
                self.scan_stop_requested = False
                return
            self.send_message_sync(chat_id, "📊 Initializing scanner...")
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            from socmed import SocMedChecker
            self.scanner = SocMedChecker(
                timeout=self.config.get('timeout', 10),
                max_workers=self.config.get('workers', 20),
                verbose=False,
                quiet=True,
                config=self.config
            )
            platforms = {}
            if 'all' in self.selected_platforms:
                platforms['all'] = True
            else:
                for platform in self.selected_platforms:
                    platforms[platform] = True
            self.scanner.platforms = platforms
            custom_rules = self.config.get('custom_rules')
            if custom_rules and os.path.exists(custom_rules):
                self.scanner.load_custom_rules(custom_rules)
            domains = self.domains
            if self.scan_stop_requested:
                self.scan_running = False
                self.scan_stop_requested = False
                self.send_message_sync(chat_id, "🛑 Scan stopped before starting!")
                return
            self.send_message_sync(chat_id, f"🔍 Scanning {len(domains)} domains...")
            self.scanner.total_domains = len(domains)
            self.scanner.completed_count = 0
            total_domains = len(domains)
            for idx, domain in enumerate (domains, 1):
                if self.scan_stop_requested:
                    self.scan_running = False
                    self.scan_stop_requested = False
                    progress = min(idx - 1, total_domains)
                    self.send_message_sync(chat_id, f"🛑 Scan stopped! Processed {progress}/{total_domains} domains.")
                    break
                try:
                    self.scanner.check_domain(domain)
                except Exception as e:
                    self.send_message_sync(chat_id, f"⚠️ Error scanning {domain}: {str(e)[:50]}")
                self.scanner.completed_count = idx
                if idx % 5 == 0 or idx == total_domains:
                   progress = min(idx, total_domains)
                   self.send_message_sync(
                       chat_id,
                       f"📊 Progress: {progress}/{total_domains} domains"
                   )
            if self.scan_stop_requested:
                self.scan_running = False
                self.scan_stop_requested = False
                return
                
            self.send_message_sync(chat_id, "📊 Analyzing results...")
            self.scan_results = self.scanner.results
            self.scan_stats = self.scanner.stats
            self.scan_stats['total'] = self.scanner.total_found
            self.send_message_sync(chat_id, "🔗 Checking broken links...")
            self.scanner.check_broken_links()
            self.scanner.export_broken_links("broken_links.txt")
            self.scanner.save_results("url_results.txt")
            self.scanner.save_to_database()
            user_dir = self.get_user_dir(chat_id)
            result_dir = os.path.join(user_dir, "results")
            os.makedirs(result_dir, exist_ok=True)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            if os.path.exists("url_results.txt"):
                user_results = os.path.join(result_dir, f"url_results_{timestamp}.txt")
                shutil.copy("url_results.txt", user_results)
            if os.path.exists("broken_links.txt"):
                user_broken = os.path.join(result_dir, f"broken_links_{timestamp}.txt")
                shutil.copy("broken_links.txt", user_broken)
            self.scan_complete = True
            elapsed = time.time() - self.scan_start_time
            elapsed_str = self.format_time(elapsed)
            completion_message = f"✅ *Scan Complete!*\n\n"
            completion_message += f"⏱️ Time: {elapsed_str}\n"
            completion_message += f"📊 Domains: {len(domains)}\n"
            completion_message += f"🔗 Links: {self.scanner.total_found}\n"
            completion_message += f"🔹 Active: {len(self.scanner.active_links)}\n"
            completion_message += f"🔸 Broken: {len(self.scanner.broken_links)}\n\n"
            completion_message += f"📁 Results saved to your personal folder\n\n"
            if self.scanner.stats:
                completion_message += "*Statistics:*\n"
                for platform, count in sorted(self.scanner.stats.items(), key=lambda x: x[1], reverse=True):
                    completion_message += f"• {platform}: {count}\n"
            keyboard = [
                [InlineKeyboardButton("📤 Export", callback_data='export_start')],
                [InlineKeyboardButton("🔍 Broken Links", callback_data='broken')],
                [InlineKeyboardButton("📂 Saved Files", callback_data='saved_files')],
                [InlineKeyboardButton("🔙 Menu", callback_data='back_start')]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            self.send_photo_sync(chat_id, completion_message, reply_markup)
            if os.path.exists("url_results.txt"):
                self.send_document_sync(chat_id, "url_results.txt", "📊 Results")
            if self.scanner.broken_links and os.path.exists("broken_links.txt"):
                self.send_document_sync(chat_id, "broken_links.txt", "🔸 Broken Links")
            self.scan_running = False
        except Exception as e:
            error_message = f"❌ *Scan Failed!*\n\n```\n{str(e)[:300]}\n```"
            self.send_photo_sync(chat_id, error_message)
            self.scan_running = False
            self.scan_complete = True
            error_log = traceback.format_exc()
            with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f:
                f.write(error_log)
                temp_file = f.name
            self.send_document_sync(chat_id, temp_file, "❌ Error Log")
            os.unlink(temp_file)
            print(f"[ERR] run_scan: {error_log}")
    
    async def handle_document(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        try:
            chat_id = update.effective_chat.id
            user_id = update.effective_user.id
            self.bot = context.bot
            self.application = context.application
            self.loop = asyncio.get_event_loop()
            self.current_chat_id = chat_id
            if not self.is_authorized(user_id):
                await self.safe_send_message(chat_id, "⛔ Access Denied, Contact Owner for permission: @CayberModsPy.")
                return
            document = update.message.document
            if not document or not document.file_name:
                await self.safe_send_message(chat_id, "❌ Send files with the extension `.txt`")
                return
            if not document.file_name.lower().endswith('.txt'):
                await self.safe_send_message(
                    chat_id, 
                    f"❌ File `{document.file_name}` not supported!\n\n"
                    "📌 Send files with extension `.txt`\n"
                    "Example:  `domains.txt`"
                )
                return
            try:
                file = await context.bot.get_file(document.file_id)
                with tempfile.NamedTemporaryFile(mode='wb', suffix='.txt', delete=False) as f:
                    await file.download_to_drive(f.name)
                    temp_file = f.name
                with open(temp_file, 'r', encoding='utf-8') as f:
                    raw_lines = [line.strip() for line in f if line.strip()]
                valid_domains = []
                invalid_lines = []
                for line in raw_lines:
                    if line.startswith('#'):
                        continue
                    domain = self.extract_domain_from_url(line)
                    if domain:
                        valid_domains.append(domain)
                    else:
                        invalid_lines.append(line)
                if not valid_domains:
                    error_msg = "❌ *No valid domains found!*\n\n"
                    error_msg += "Domain or URL must be:\n"
                    error_msg += "• `example.com`\n"
                    error_msg += "• `http://example.com`\n"
                    error_msg += "• `https://example.com`\n"
                    error_msg += "• `sub.example.com`\n\n"
                    if invalid_lines:
                        error_msg += f"❌ *Invalid line:*\n"
                        for inv in invalid_lines[:5]:
                            error_msg += f"• `{inv}`\n"
                        if len(invalid_lines) > 5:
                            error_msg += f"• ... And {len(invalid_lines)-5} other"
                    await self.safe_send_message(chat_id, error_msg)
                    os.unlink(temp_file)
                    return
                if invalid_lines:
                    warn_msg = f"⚠️ *{len(invalid_lines)} ignored line* (not a valid domain/URL)\n"
                    for inv in invalid_lines[:3]:
                        warn_msg += f"• `{inv}`\n"
                    if len(invalid_lines) > 3:
                        warn_msg += f"• ... and {len(invalid_lines)-3} other"
                    await self.safe_send_message(chat_id, warn_msg)
                self.save_domains_to_user(chat_id, valid_domains, document.file_name)
                self.domains = valid_domains
                domain_list = '\n'.join([f"• {d}" for d in valid_domains[:10]])
                domain_list += f"\n\n... and {len(valid_domains)-10} more" if len(valid_domains) > 10 else ""
                keyboard = [
                    [InlineKeyboardButton("🚀 Start Scan", callback_data='scan_start')],
                    [InlineKeyboardButton("📋 Show Domains", callback_data='domains')],
                    [InlineKeyboardButton("📂 Saved Files", callback_data='saved_files')],
                    [InlineKeyboardButton("🔙 Menu", callback_data='back_start')]
                ]
                reply_markup = InlineKeyboardMarkup(keyboard)
                await self.safe_send_photo(
                    chat_id,
                    f"✅ *Loaded {len(valid_domains)} valid domains!*\n\n{domain_list}\n\n📁 Saved to your personal folder",
                    reply_markup
                )
                os.unlink(temp_file)
            except Exception as e:
                await self.safe_send_message(chat_id, f"❌ Failed: {str(e)}")
                if os.path.exists(temp_file):
                    os.unlink(temp_file)
        except Exception as e:
            print(f"[ERR] handle_document: {traceback.format_exc()}")
            await self.safe_send_message(chat_id, f"❌ Error processing file: {str(e)[:100]}")
    
    async def handle_button_callback(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        try:
            query = update.callback_query
            try:
                await query.answer()
            except Exception as e:
                print(f"[WARN] Failed to answer callback: {e}")
            chat_id = query.message.chat_id
            self.bot = context.bot
            self.application = context.application
            self.loop = asyncio.get_event_loop()
            self.current_chat_id = chat_id
            data = query.data
            if data == 'back_start':
                await self.cmd_start(update, context)
            elif data == 'help':
                await self.cmd_help(update, context)
            elif data == 'status':
                await self.cmd_status(update, context)
            elif data == 'history':
                await self.cmd_history(update, context)
            elif data == 'domains':
                await self.cmd_domains(update, context)
            elif data == 'config':
                await self.cmd_config(update, context)
            elif data == 'broken':
                await self.cmd_broken(update, context)
            elif data == 'clear_domains':
                self.domains = []
                await self.safe_send_photo(chat_id, "🗑️ Domains cleared!")
                await self.cmd_start(update, context)
            elif data == 'toggle_recursive':
                self.subfinder_recursive = not self.subfinder_recursive
                status = "ON" if self.subfinder_recursive else "OFF"
                await self.safe_send_photo(chat_id, f"🔄 Recursive mode: *{status}*")
                await self.cmd_start(update, context)
            elif data == 'upload_file':
                await self.safe_send_photo(
                    chat_id,
                    "📤 *Upload Domain File*\n\n"
                    "Send a .txt file with domains or URLs.\n"
                    "One domain per line.\n\n"
                    "Example:\n"
                    "example.com\n"
                    "http://testsite.org\n"
                    "https://demo.net\n"
                    "sub.example.com"
                )
            elif data == 'subfinder_menu':
                recursive_status = "ON" if self.subfinder_recursive else "OFF"
                await self.safe_send_photo(
                    chat_id,
                    f"🌐 *Subfinder Tool*\n\n"
                    f"Send a domain to scan (e.g., example.com or http://example.com)\n"
                    f"Or use /subfinder <domain>\n\n"
                    f"Recursive: *{recursive_status}*\n"
                    f"Click '🔄 Toggle Recursive' to change mode\n"
                    f"📁 Results saved to your personal folder"
                )
            elif data == 'stop_subfinder':
                self.subfinder_stop_requested = True
                self.subfinder_running = False
                self.loading_stop = True
                if self.subfinder_process:
                    try:
                        self.subfinder_process.terminate()
                        self.subfinder_process.kill()
                    except:
                        pass
                await self.safe_send_photo(chat_id, "🛑 Subfinder stopped!")
            elif data == 'scan_start':
                await self.cmd_scan(update, context)
            elif data == 'stop_scan':
                self.scan_stop_requested = True
                self.scan_running = False
                if self.scanner:
                    try:
                        self.scanner.scan_running = False
                    except:
                        pass
                await self.safe_send_photo(chat_id, "🛑 Scan stopped!")
            elif data == 'export_start':
                await self.cmd_export(update, context)
            elif data == 'saved_files':
                await self.cmd_saved(update, context)
            elif data == 'load_menu':
                await self.cmd_load(update, context)
            elif data == 'clear_domains_subdomains':
                deleted = self.clear_user_domains_and_subdomains(chat_id)
                self.domains = []
                await self.safe_send_photo(
                    chat_id,
                    f"🗑️ *Domains & Subdomains Cleared!*\n\nDeleted {deleted['domains']} domain files and {deleted['subdomains']} subdomain files."
                )
                await self.cmd_start(update, context)
            elif data == 'clear_all_user_data':
                user_dir = self.get_user_dir(chat_id)
                try:
                    shutil.rmtree(user_dir)
                    self.domains = []
                    await self.safe_send_photo(chat_id, "🗑️ All your saved files have been cleared!")
                except Exception as e:
                    await self.safe_send_message(chat_id, f"❌ Failed to clear: {str(e)}")
                await self.cmd_start(update, context)
            elif data.startswith('load_domain_'):
                filename = data.replace('load_domain_', '')
                domains = self.load_domains_from_user(chat_id, filename)
                if domains:
                    self.domains = domains
                    await self.safe_send_photo(
                        chat_id,
                        f"✅ Loaded {len(domains)} domains from `{filename}`",
                        InlineKeyboardMarkup([
                            [InlineKeyboardButton("🚀 Start Scan", callback_data='scan_start')],
                            [InlineKeyboardButton("📋 Show Domains", callback_data='domains')],
                            [InlineKeyboardButton("🔙 Back", callback_data='back_start')]
                        ])
                    )
                else:
                    await self.safe_send_message(chat_id, f"❌ No domains found in `{filename}`")
            elif data.startswith('platform_'):
                platform = data.replace('platform_', '')
                if platform == 'all':
                    self.selected_platforms = ['all']
                    try:
                        await query.edit_message_text("✅ Selected: All Platforms")
                    except:
                        pass
                elif platform == 'start':
                    if not self.selected_platforms:
                        await self.safe_send_message(chat_id, "❌ Select at least one platform!")
                        return
                    if not self.domains:
                        await self.safe_send_message(chat_id, "❌ No domains loaded!")
                        return
                    await self.start_scan(update, context)
                else:
                    if platform in self.selected_platforms:
                        self.selected_platforms.remove(platform)
                    else:
                        self.selected_platforms.append(platform)
                    keyboard = [
                        [InlineKeyboardButton("✅ All Platforms", callback_data='platform_all')],
                        [InlineKeyboardButton("📸 Instagram", callback_data='platform_instagram')],
                        [InlineKeyboardButton("✈️ Telegram", callback_data='platform_telegram')],
                        [InlineKeyboardButton("▶️ YouTube", callback_data='platform_youtube')],
                        [InlineKeyboardButton("🎵 TikTok", callback_data='platform_tiktok')],
                        [InlineKeyboardButton("🐦 Twitter", callback_data='platform_twitter')],
                        [InlineKeyboardButton("📘 Facebook", callback_data='platform_facebook')],
                        [InlineKeyboardButton("💼 LinkedIn", callback_data='platform_linkedin')],
                        [InlineKeyboardButton("🐙 GitHub", callback_data='platform_github')],
                        [InlineKeyboardButton("▶️ Reddit", callback_data='platform_reddit')],
                        [InlineKeyboardButton("🎮 Discord", callback_data='platform_discord')],
                        [InlineKeyboardButton("🎵 Spotify", callback_data='platform_spotify')],
                        [InlineKeyboardButton("📝 Medium", callback_data='platform_medium')],
                        [InlineKeyboardButton("🎮 Twitch", callback_data='platform_twitch')],
                        [InlineKeyboardButton("🚀 Start Scan", callback_data='platform_start')],
                        [InlineKeyboardButton("🔙 Back", callback_data='back_start')]
                    ]
                    reply_markup = InlineKeyboardMarkup(keyboard)
                    selected = ', '.join(self.selected_platforms) if self.selected_platforms else 'None'
                    try:
                        await query.edit_message_text(
                            f"🎯 *Select Platforms*\nSelected: {selected}",
                            reply_markup=reply_markup
                        )
                    except:
                        pass
            elif data.startswith('export_'):
                format_type = data.replace('export_', '')
                if format_type == 'cancel':
                    try:
                        await query.edit_message_text("❌ Cancelled.")
                    except:
                        pass
                    return
                filename = f"results.{format_type}"
                try:
                    from socmed import SocMedChecker
                    checker = SocMedChecker(quiet=True)
                    checker.results = self.scan_results
                    checker.stats = self.scan_stats
                    if format_type == 'txt':
                        checker.save_results(filename)
                    elif format_type == 'csv':
                        checker.export_csv(filename)
                    elif format_type == 'json':
                        checker.export_json(filename)
                    if os.path.exists(filename):
                        user_dir = self.get_user_dir(chat_id)
                        result_dir = os.path.join(user_dir, "results")
                        os.makedirs(result_dir, exist_ok=True)
                        user_filename = os.path.join(result_dir, f"results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.{format_type}")
                        shutil.copy(filename, user_filename)
                        await self.safe_send_document(chat_id, filename, f"📊 {format_type.upper()} Export")
                        os.remove(filename)
                    try:
                        await query.edit_message_text(f"✅ Exported as {format_type.upper()}")
                    except:
                        pass
                except Exception as e:
                    await self.safe_send_message(chat_id, f"❌ Export failed: {str(e)}")
        except (TimedOut, NetworkError) as e:
            try:
                await self.safe_send_message(
                    update.effective_chat.id,
                    f"⏱️ *Connection issue*\n\nPlease try again. If the problem persists, contact @CayberModsPy"
                )
            except:
                pass
            print(f"[ERR] Network error in callback: {e}")
        except Exception as e:
            try:
                error_msg = f"❌ *Error*\n\n```\n{str(e)[:300]}\n```"
                await self.safe_send_message(update.effective_chat.id, error_msg)
            except:
                pass
            print(f"[ERR] handle_button_callback: {traceback.format_exc()}")
    
    async def handle_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        try:
            chat_id = update.effective_chat.id
            self.bot = context.bot
            self.application = context.application
            self.loop = asyncio.get_event_loop()
            self.current_chat_id = chat_id
            if update.message.document:
                await self.handle_document(update, context)
                return
            if update.message.text:
                text = update.message.text.strip()
                if '\n' in text:
                    lines = [line.strip() for line in text.split('\n') if line.strip()]
                    valid_domains = []
                    for line in lines:
                        if line.startswith('#'):
                            continue
                        domain = self.extract_domain_from_url(line)
                        if domain:
                            valid_domains.append(domain)
                    if valid_domains:
                        self.domains = valid_domains
                        self.save_domains_to_user(chat_id, valid_domains)
                        keyboard = [
                            [InlineKeyboardButton("🚀 Start Scan", callback_data='scan_start')],
                            [InlineKeyboardButton("📋 Show Domains", callback_data='domains')]
                        ]
                        reply_markup = InlineKeyboardMarkup(keyboard)
                        await self.safe_send_photo(
                            chat_id,
                            f"✅ Loaded {len(valid_domains)} domains from message!\n📁 Saved to your personal folder",
                            reply_markup
                        )
                        return
                    else:
                        await self.safe_send_message(
                            chat_id,
                            "❌ No valid domains found.\n"
                            "Format: `example.com`, `http://example.com`, or `https://example.com`"
                        )
                        return
                if self.is_valid_domain_or_url(text):
                    domain = self.extract_domain_from_url(text)
                    if domain:
                        if self.current_domain != domain:
                            self.domains = []
                            await self.safe_send_photo(
                                chat_id,
                                f"🗑️ Cleared previous domains.\n"
                                f"🎯 New target: `{domain}`"
                            )
                        await self.run_subfinder(chat_id, text)  
                        return
                    else:
                        await self.safe_send_message(
                            chat_id,
                            f"❌ `{text}` not a valid domain.\n\n"
                            "Correct domain format:\n"
                            "• `example.com`\n"
                            "• `http://example.com`\n"
                            "• `https://example.com`\n"
                            "• `sub.example.com`"
                        )
                        return
                await self.safe_send_photo(
                    chat_id,
                    "🤖 *Send domain, URL, or file .txt*\n\n"
                    "📌 *How to use:*\n"
                    "• Send domain: `example.com`\n"
                    "• Submit URL: `http://example.com` or `https://example.com`\n"
                    "• Send a `.txt` file containing a list of domains/URLs\n"
                    "• Send messages with multiple domains (1 per line)\n\n"
                    "📚 Type /help for help\n"
                    "📁 All data is saved to your personal folder"
                )
        except Exception as e:
            print(f"[ERR] handle_message: {traceback.format_exc()}")
    
    def format_time(self, seconds: float) -> str:
        minutes = int(seconds // 60)
        seconds = int(seconds % 60)
        hours = int(minutes // 60)
        minutes = minutes % 60
        if hours > 0:
            return f"{hours}h {minutes}m {seconds}s"
        elif minutes > 0:
            return f"{minutes}m {seconds}s"
        else:
            return f"{seconds}s"

def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    try:
        if update and hasattr(update, 'effective_chat') and update.effective_chat:
            chat_id = update.effective_chat.id
            error_msg = f"⚠️ *Error*\n\n```\n{str(context.error)[:300]}\n```\n\nIf this persists, contact @CayberModsPy"
            if hasattr(context, 'bot_data') and 'controller' in context.bot_data:
                controller = context.bot_data['controller']
                asyncio.create_task(controller.safe_send_message(chat_id, error_msg))
    except:
        pass
    print(f"[ERR] {context.error}")
    print(traceback.format_exc())

def run_bot(config_path: str):
    try:
        from modular.banner import print_banner
        print_banner()
    except:
        ui.emit("INF", "SOCMED Telegram C2 Controller")
    ui.emit("INF", "Config", config_path)
    ui.emit("INF", "User data directory", "user_data/")
    print()
    controller = TelegramC2Controller(config_path)
    domain_file = controller.config.get('domain_file', 'domains.txt')
    if os.path.exists(domain_file) and not controller.domains:
        try:
            with open(domain_file, 'r') as f:
                domains = []
                for line in f:
                    line = line.strip()
                    if line and not line.startswith('#'):
                        domain = controller.extract_domain_from_url(line)
                        if domain:
                            domains.append(domain)
                controller.domains = domains
            ui.emit("OK", f"Loaded {len(controller.domains)} domains", domain_file)
        except Exception as e:
            ui.emit("WRN", "Failed to load domains", str(e))
    controller.selected_platforms = controller.config.get('platforms', ['all'])
    if not controller.bot_token:
        ui.emit("ERR", "Bot token not found")
        sys.exit(1)
    try:
        application = (
            Application.builder()
            .token(controller.bot_token)
            .connect_timeout(30.0)
            .read_timeout(30.0)
            .write_timeout(30.0)
            .pool_timeout(30.0)
            .build()
        )
        controller.application = application
        controller.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(controller.loop)
        application.bot_data['controller'] = controller
        for command, handler in controller.commands.items():
            application.add_handler(CommandHandler(command, handler))
        application.add_handler(CallbackQueryHandler(controller.handle_button_callback))
        application.add_handler(MessageHandler(filters.Document.ALL, controller.handle_document))
        application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, controller.handle_message))
        application.add_error_handler(error_handler)
        ui.emit("OK", "Bot started. Press Ctrl+C to stop")
        ui.emit("INF", "Runtime settings", "timeout 30s · max retries 3 · isolated user data")
        print()
        application.run_polling(allowed_updates=Update.ALL_TYPES)
    except TimedOut as e:
        ui.emit("ERR", "Connection timeout. Check your internet")
        sys.exit(1)
    except Exception as e:
        ui.emit("ERR", "Failed to start bot", str(e))
        print(traceback.format_exc())
        sys.exit(1)

if __name__ == "__main__":
    try:
        signal.signal(signal.SIGINT, lambda s, f: sys.exit(0))
        signal.signal(signal.SIGTERM, lambda s, f: sys.exit(0))
        config_path = sys.argv[1] if len(sys.argv) > 1 else "config/config.yaml"
        run_bot(config_path)
    except KeyboardInterrupt:
        ui.emit("WRN", "Bot stopped by user")
        sys.exit(0)
    except Exception as e:
        ui.emit("ERR", str(e))
        print(traceback.format_exc())
        sys.exit(1)