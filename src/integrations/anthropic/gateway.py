import anthropic
import json
import time
import asyncio
from src.core.config import settings
from src.integrations.anthropic.schemas import TextMessage
from src.integrations.anthropic.prompts import get_prompt


class AnthropicClient:
    """Client for interacting with Anthropic's Claude models."""

    def __init__(self, model=settings.ANTHROPIC_MODEL):
        self.client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)
        self.model = model

    def get_chat_response(self, user_id, chat):
        """
        Method for getting chat from Claude based on context.
        """
        try:
            start_time = time.time()
            print(f"[DEBUG] ID-{user_id}: Generating chat response")

            system_prompt = get_prompt("assistant")
            chat_history_prompt = get_prompt("chat", messages=chat)
            chat_history_message = TextMessage(
                role="user",
                content=chat_history_prompt,
                caching=True
            ).to_dict()

            set_time = time.time()
            response = self.client.messages.create(
                model=self.model,
                max_tokens=settings.ANTHROPIC_MAX_TOKENS,
                cache_control={"type": "ephemeral", "ttl": "1h"},
                system=system_prompt,
                messages=[chat_history_message]
            )
            print(f"[DEBUG] ID-{user_id}: Anthropic response time: {time.time() - set_time:.2f}s")

            # Extracting the text content from the response
            response_length = len(response.content)
            content = response.content[response_length - 1].text.replace("```json", "").replace("```", "").strip()
            if len(content) >= settings.ANTHROPIC_MAX_TOKENS:
                print(
                    f"[WARNING] REQUEST-{user_id}: Response content length ({len(content)}) exceeds max tokens ({settings.ANTHROPIC_MAX_TOKENS}).")
            content_json = json.loads(content)

            print(
                f"[DEBUG] REQUEST-{user_id}: Anthropic chat response time: {time.time() - start_time:.2f}s")

            if "reasoning" in content_json:
                print(f"[DEBUG] REQUEST-{user_id}: Chat response reasoning: {content_json['reasoning']}")

            return content_json["prompt"], content_json["min_price"], content_json["max_price"], \
                content_json["gender"], content_json["currency"], content_json['reasoning'], content_json["status"]
        except Exception as e:
            print(f"[ERROR] REQUEST-{user_id}: Failed to generate chat response: {e}")
            return [], None, None, None, None, None, 'inference_error'

    def get_complement_response(self, user_id, query):
        """
        Method for getting complementary product suggestions from Claude based on context.
        """
        try:
            start_time = time.time()
            print(f"[DEBUG] ID-{user_id}: Generating complement response")

            system_prompt = get_prompt("complementary")
            query_prompt = get_prompt("query", query=query)

            query_message = TextMessage(
                role="user",
                content=query_prompt,
                caching=True
            ).to_dict()

            set_time = time.time()
            response = self.client.messages.create(
                model=self.model,
                max_tokens=settings.ANTHROPIC_MAX_TOKENS,
                cache_control={"type": "ephemeral", "ttl": "1h"},
                system=system_prompt,
                messages=[query_message]
            )
            print(f"[DEBUG] ID-{user_id}: Anthropic response time: {time.time() - set_time:.2f}s")

            # Extracting the text content from the response
            response_length = len(response.content)
            content = response.content[response_length - 1].text.replace("```json", "").replace("```", "").strip()
            if len(content) >= settings.ANTHROPIC_MAX_TOKENS:
                print(
                    f"[WARNING] REQUEST-{user_id}: Response content length ({len(content)}) exceeds max tokens ({settings.ANTHROPIC_MAX_TOKENS}).")
            content_json = json.loads(content)

            print(
                f"[DEBUG] REQUEST-{user_id}: Anthropic complement response time: {time.time() - start_time:.2f}s")

            return content_json["queries"], "ok"
        except Exception as e:
            print(f"[ERROR] REQUEST-{user_id}: Failed to generate chat response: {e}")
            return [], 'inference_error'

    def get_complement_raw_response(self, user_id, target_item):
        """
        Method for getting complementary product suggestions from Claude based on context.
        """
        try:
            start_time = time.time()
            print(f"[DEBUG] ID-{user_id}: Generating complement raw response")

            system_prompt = get_prompt("complementary_raw")
            metadata_prompt = get_prompt("item_metadata", target_item=target_item)

            metadata_message = TextMessage(
                role="user",
                content=metadata_prompt,
                caching=True
            ).to_dict()

            set_time = time.time()
            response = self.client.messages.create(
                model=self.model,
                max_tokens=settings.ANTHROPIC_MAX_TOKENS,
                cache_control={"type": "ephemeral", "ttl": "1h"},
                system=system_prompt,
                messages=[metadata_message]
            )
            print(f"[DEBUG] ID-{user_id}: Anthropic response time: {time.time() - set_time:.2f}s")

            # Extracting the text content from the response
            response_length = len(response.content)
            content = response.content[response_length - 1].text.replace("```json", "").replace("```", "").strip()
            if len(content) >= settings.ANTHROPIC_MAX_TOKENS:
                print(
                    f"[WARNING] ID-{user_id}: Response content length ({len(content)}) exceeds max tokens ({settings.ANTHROPIC_MAX_TOKENS}).")
            content_json = json.loads(content)

            print(
                f"[DEBUG] ID-{user_id}: Anthropic complement raw response time: {time.time() - start_time:.2f}s")

            return content_json["queries"], "ok"
        except Exception as e:
            print(f"[ERROR] ID-{user_id}: Failed to generate complement raw response: {e}")
            return [], 'inference_error'

    def get_refine_response(self, user_id, refine_item, outfit_items):
        """
        Method for getting refined product suggestions from Claude based on context.
        """
        try:
            start_time = time.time()
            print(f"[DEBUG] ID-{user_id}: Generating refine response")

            system_prompt = get_prompt("refine")
            metadata_prompt = get_prompt("metadata", refine_item=refine_item, outfit_items=outfit_items)

            metadata_message = TextMessage(
                role="user",
                content=metadata_prompt,
                caching=True
            ).to_dict()

            set_time = time.time()
            response = self.client.messages.create(
                model=self.model,
                max_tokens=settings.ANTHROPIC_MAX_TOKENS,
                cache_control={"type": "ephemeral", "ttl": "1h"},
                system=system_prompt,
                messages=[metadata_message]
            )
            print(f"[DEBUG] ID-{user_id}: Anthropic response time: {time.time() - set_time:.2f}s")

            # Extracting the text content from the response
            response_length = len(response.content)
            content = response.content[response_length - 1].text.replace("```json", "").replace("```", "").strip()
            if len(content) >= settings.ANTHROPIC_MAX_TOKENS:
                print(
                    f"[WARNING] REQUEST-{user_id}: Response content length ({len(content)}) exceeds max tokens ({settings.ANTHROPIC_MAX_TOKENS}).")
            content_json = json.loads(content)

            print(
                f"[DEBUG] REQUEST-{user_id}: Anthropic refine response time: {time.time() - start_time:.2f}s")

            return content_json["query"], "ok"
        except Exception as e:
            print(f"[ERROR] REQUEST-{user_id}: Failed to generate refine response: {e}")
            return [], 'inference_error'


# Global singleton instance
anthropic_client = AnthropicClient()
