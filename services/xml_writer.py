import xml.etree.ElementTree as ET
from xml.dom import minidom
from typing import Dict, Any
import os

from models import XmlSettings


class XmlWriter:
    def __init__(self, settings: XmlSettings):
        self.settings = settings
        self.root = None
        self.output_path = None

    def initialize(self, output_path: str) -> None:
        self.output_path = output_path

        # Ensure directory exists
        directory = os.path.dirname(output_path)
        if directory and not os.path.exists(directory):
            os.makedirs(directory)

        # Create root element
        if self.settings.namespace:
            nsmap = {self.settings.namespace_prefix or '': self.settings.namespace}
            self.root = ET.Element(
                f"{{{self.settings.namespace}}}{self.settings.root_element}" if self.settings.namespace else self.settings.root_element
            )
            if self.settings.namespace_prefix:
                self.root.set(f'xmlns:{self.settings.namespace_prefix}', self.settings.namespace)
            else:
                self.root.set('xmlns', self.settings.namespace)
        else:
            self.root = ET.Element(self.settings.root_element)

    def write_row(self, elements: Dict[str, Any], attributes: Dict[str, str]) -> None:
        if self.root is None:
            raise RuntimeError("Writer not initialized")

        # Create row element
        if self.settings.namespace:
            row_elem = ET.SubElement(
                self.root,
                f"{{{self.settings.namespace}}}{self.settings.row_element}" if self.settings.namespace else self.settings.row_element
            )
        else:
            row_elem = ET.SubElement(self.root, self.settings.row_element)

        # Add attributes
        for attr_name, attr_value in attributes.items():
            row_elem.set(attr_name, str(attr_value))

        # Add elements
        self._add_elements(row_elem, elements)

    def _add_elements(self, parent: ET.Element, elements: Dict[str, Any]) -> None:
        for key, value in elements.items():
            if isinstance(value, dict):
                child = ET.SubElement(parent, key)
                self._add_elements(child, value)
            else:
                child = ET.SubElement(parent, key)
                child.text = str(value) if value is not None else ''

    def finalize(self) -> None:
        if self.root is None or self.output_path is None:
            raise RuntimeError("Writer not initialized")

        # Convert to string
        if self.settings.indent_output:
            xml_str = minidom.parseString(ET.tostring(self.root, encoding='unicode')).toprettyxml(indent='  ')
            # Remove extra blank lines
            lines = [line for line in xml_str.split('\n') if line.strip()]
            xml_str = '\n'.join(lines)
        else:
            xml_str = ET.tostring(self.root, encoding='unicode')

        # Write to file
        with open(self.output_path, 'w', encoding=self.settings.encoding) as f:
            f.write(xml_str)
