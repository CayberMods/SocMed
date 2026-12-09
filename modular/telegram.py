import requests
import json
from colorama import init, Fore, Style

init(autoreset=True)

class TelegramNotifier:
    def __init__(self, bot_token, chat_id):
        self.bot_token = bot_token
        self.chat_id = chat_id
        self.base_url = f"https://api.telegram.org/bot{bot_token}"
    
    def send_message(self, message, parse_mode='HTML'):
        try:
            url = f"{self.base_url}/sendMessage"
            payload = {
                'chat_id': self.chat_id,
                'text': message,
                'parse_mode': parse_mode,
                'disable_web_page_preview': True
            }
            response = requests.post(url, json=payload, timeout=10)
            return response.json().get('ok', False)
        except Exception as e:
            print(f"{Style.BRIGHT}{Fore.RED}[TELEGRAM ERROR] {e}{Fore.RESET}{Style.RESET_ALL}")
            return False
    
    def send_file(self, file_path, caption=None):
        try:
            url = f"{self.base_url}/sendDocument"
            with open(file_path, 'rb') as f:
                files = {'document': f}
                data = {'chat_id': self.chat_id}
                if caption:
                    data['caption'] = caption
                    data['parse_mode'] = 'HTML'
                response = requests.post(url, files=files, data=data, timeout=30)
                return response.json().get('ok', False)
        except Exception as e:
            print(f"{Style.BRIGHT}{Fore.RED}[TELEGRAM ERROR] {e}{Fore.RESET}{Style.RESET_ALL}")
            return False
    
    def format_results_message(self, results, stats, total_domains, elapsed_time):
        found_links = [r for r in results if r.get('link') and r['link'] not in ['Not Found', 'Error']]
        broken_links = [r for r in found_links if r.get('broken', False)]
        active_links = [r for r in found_links if not r.get('broken', False)]
        
        message = f"<b>SOCMED Scan Completed</b>\n\n"
        message += f"<b>Total Domains:</b> {total_domains}\n"
        message += f"<b>Total Links Found:</b> {len(found_links)}\n"
        message += f"<b>Active Links:</b> {len(active_links)}\n"
        message += f"<b>Broken Links:</b> {len(broken_links)}\n"
        message += f"<b>Time Elapsed:</b> {elapsed_time:.2f}s\n\n"
        
        if stats:
            message += "<b>Platform Statistics:</b>\n"
            for platform, count in sorted(stats.items(), key=lambda x: x[1], reverse=True):
                message += f"  {platform.upper()}: {count}\n"
        
        if broken_links:
            message += f"\n<b>Broken Links ({len(broken_links)}):</b>\n"
            for link in broken_links[:10]:
                message += f"  <code>{link['link']}</code> - {link.get('platform', '').upper()}\n"
            if len(broken_links) > 10:
                message += f"  ... and {len(broken_links) - 10} more\n"
        
        return message
    
    def send_scan_summary(self, results, stats, total_domains, elapsed_time):
        message = self.format_results_message(results, stats, total_domains, elapsed_time)
        return self.send_message(message)
    
    def send_start_notification(self, total_domains, platforms, output_file):
        platform_list = ', '.join(platforms) if platforms else 'ALL'
        message = f"<b>SOCMED Scan Started</b>\n\n"
        message += f"<b>Domains:</b> {total_domains}\n"
        message += f"<b>Platforms:</b> {platform_list}\n"
        message += f"<b>Output:</b> {output_file}\n"
        return self.send_message(message)