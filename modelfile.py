import os

class Template:
    def __init__(self):
        self._from = ''
        self._template = """"""
        self._parameter = {
            'num_ctx': 4096,
            'stop': [
                "<|im_start|>",
                "<|im_end|>"
            ]
        }
        self._messages = []

    def use_template(self, template=None):
        if template is None:
            raise Exception('missing template name')
        
        self._template = open(os.path.join('template', template.lower() + '.txt'), 'r').read()

    def _format_parameters(self, parameter=None):
        if parameter is None:
            parameter = self._parameter

        res = ''
        for key, value in parameter.items():
            if isinstance(value, list):
                for v in value:
                    res += 'PARAMETER ' + key + ' "' + str(v) + '"\n'
            else:
                res += 'PARAMETER ' + key  +  ' '  + str(value) + '\n'

        return res.strip()

    
    def set_model(self, model):
        self._from = 'FROM ' + model

    def add_message(self, role, content):
        """Add a message to the model's message history.

        Args:
            role: One of 'system', 'user', or 'assistant'
            content: The message content
        """
        if role not in ['system', 'user', 'assistant']:
            raise ValueError(f"Invalid role: {role}. Must be 'system', 'user', or 'assistant'")
        self._messages.append((role, content))

    def set_readme(self, readme_content):
        """Set a README/description for the model using a system message.

        This adds a system message that describes the model, which will be
        visible when users run 'ollama show <model>'.

        Args:
            readme_content: The README/description text
        """
        self.add_message('system', readme_content)

    def _format_messages(self):
        """Format MESSAGE instructions for the Modelfile."""
        if not self._messages:
            return ''

        res = []
        for role, content in self._messages:
            # Escape quotes in content
            escaped_content = content.replace('"', '\\"')
            res.append(f'MESSAGE {role} "{escaped_content}"')

        return '\n'.join(res)

    def get(self):
        parts = [self._from, self._template, self._format_parameters()]

        # Add messages if any
        messages = self._format_messages()
        if messages:
            parts.append(messages)

        return '\n'.join(parts)

    def get_template_and_parameters(self):
        """Returns the Modelfile content without the FROM instruction."""
        parts = [self._template, self._format_parameters()]

        # Add messages if any
        messages = self._format_messages()
        if messages:
            parts.append(messages)

        return '\n'.join(parts)