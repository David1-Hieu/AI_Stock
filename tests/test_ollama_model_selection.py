import unittest
from unittest.mock import Mock, patch
from agent import ollama_client as module

class ModelSelectionTests(unittest.TestCase):
    def tearDown(self): module._client_instance = None
    def test_default_never_selects_legacy_only_installed_model(self):
        module._client_instance=None
        with patch.dict(module.os.environ,{'OLLAMA_MODEL':'glm-4.7-flash:latest'}),patch.object(module,'OllamaClient') as factory:
            module.get_client();self.assertEqual(factory.call_args.kwargs['model'],'qwen3:4b-instruct-2507-q4_K_M')
    def test_explicit_model_is_preserved(self):
        module._client_instance = None
        with patch.object(module, "OllamaClient") as factory:
            module.get_client(model="chosen")
            factory.assert_called_once_with(model="chosen", base_url="http://localhost:11434")
            factory.return_value.list_models.assert_not_called()
    def test_read_timeout_explains_slow_model(self):
        with patch.object(module.OllamaClient, "_check_connection"):
            client = module.OllamaClient(model="installed")
        with patch.object(client, "_post_chat", side_effect=module.ReadTimeout):
            with self.assertRaisesRegex(module.OllamaConnectionError, "chưa phản hồi trong 180"):
                client.chat([{"role":"user","content":"test"}], timeout=180, max_attempts=1)

    def test_multiple_installed_models_do_not_change_default(self):
        module._client_instance=None
        with patch.object(module,'OllamaClient') as factory:
            module.get_client();self.assertEqual(factory.call_args.kwargs['model'],'qwen3:4b-instruct-2507-q4_K_M');factory.return_value.list_models.assert_not_called()
    def test_effective_generation_options_from_central_config(self):
        with patch.object(module.OllamaClient,'_check_connection'):client=module.OllamaClient()
        response=Mock();response.json.return_value={'message':{'content':'Xin chào'}}
        with patch.object(client,'_post_chat',return_value=response) as post:
            client.chat([{'role':'user','content':'Chào'}],max_tokens=9999)
            data=post.call_args.args[0];self.assertEqual(data['options']['num_ctx'],4096);self.assertEqual(data['options']['num_predict'],512);self.assertEqual(data['keep_alive'],'2m');self.assertEqual(data['model'],'qwen3:4b-instruct-2507-q4_K_M')
if __name__ == "__main__": unittest.main()
