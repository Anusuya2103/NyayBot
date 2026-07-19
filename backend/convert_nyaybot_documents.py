#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
NyayBot Document Converter - Preserves folder structure and categories
Converts all PDFs in the documents folder to JSON format
"""

import json
import re
import os
from pathlib import Path
from typing import Dict, List, Optional
import pdfplumber
from tqdm import tqdm

class NyayBotDocumentConverter:
    """Convert NyayBot legal documents to JSON with category preservation"""
    
    def __init__(self, input_folder: str = "documents", output_folder: str = "data"):
        self.input_folder = Path(input_folder)
        self.output_folder = Path(output_folder)
        self.output_folder.mkdir(exist_ok=True)
        
        # Category mapping for folder names
        self.category_map = {
            'Banking': 'banking',
            'Civil_Laws': 'civil',
            'Constitution': 'constitution',
            'Consumer': 'consumer',
            'Court_Judgments': 'judgments',
            'Criminal_Laws': 'criminal',
            'Cyber_Crime': 'cyber',
            'Environment': 'environment',
            'FAQs': 'faqs',
            'Forms': 'forms',
            'Government_Schemes': 'schemes',
            'Labour': 'labour',
            'Legal_Guides': 'guides',
            'Motor_Vehicles': 'motor_vehicles',
            'Property': 'property',
            'RTI': 'rti',
            'Tax': 'tax',
            'Women_Children': 'women_children'
        }
        
        # Common legal keywords by category
        self.category_keywords = {
            'consumer': ['consumer', 'complaint', 'product', 'service', 'e-commerce', 'direct selling', 'advertisement', 'dark pattern', 'mediation'],
            'labour': ['worker', 'employee', 'employer', 'wages', 'social security', 'industrial', 'occupational', 'safety'],
            'rti': ['information', 'citizen', 'public', 'disclosure', 'transparency'],
            'criminal': ['offence', 'punishment', 'crime', 'arrest', 'bail', 'trial', 'evidence', 'witness'],
            'cyber': ['data', 'privacy', 'digital', 'personal', 'information technology', 'cyber', 'security'],
            'constitution': ['fundamental right', 'directive principle', 'constitutional', 'citizenship', 'judiciary'],
            'women_children': ['women', 'children', 'domestic violence', 'sexual harassment', 'juvenile', 'pocso', 'dowry'],
            'property': ['property', 'stamp', 'registration', 'transfer', 'sale', 'mortgage'],
            'environment': ['environment', 'pollution', 'air', 'water', 'protection', 'waste'],
            'motor_vehicles': ['vehicle', 'motor', 'transport', 'driving', 'license', 'accident'],
            'banking': ['bank', 'customer', 'ombudsman', 'financial', 'banking', 'service'],
        }
    
    def extract_text_from_pdf(self, pdf_path: Path) -> str:
        """Extract text from PDF with error handling"""
        try:
            with pdfplumber.open(pdf_path) as pdf:
                text = ''
                for page in pdf.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text += page_text + '\n\n'
                return text
        except Exception as e:
            print(f"⚠️ Error extracting text from {pdf_path.name}: {e}")
            return ''
    
    def extract_act_name(self, text: str, filename: str) -> str:
        """Extract act name from text or filename"""
        # Remove file extension
        name = filename.replace('.pdf', '').replace('_', ' ')
        
        # Try to find act name in text
        act_patterns = [
            r'(?i)([A-Z][a-z]+(?: [A-Z][a-z]+)*) Act\s*,?\s*(\d{4})',
            r'(?i)THE ([A-Z][A-Z\s]+) ACT,?\s*(\d{4})',
            r'(?i)([A-Z][a-z]+(?: [A-Z][a-z]+)*) Act',
        ]
        
        for pattern in act_patterns:
            match = re.search(pattern, text)
            if match:
                if len(match.groups()) >= 2:
                    return f"{match.group(1).strip()} Act, {match.group(2)}"
                else:
                    return f"{match.group(1).strip()} Act"
        
        return name
    
    def extract_keywords(self, text: str, category: str) -> List[str]:
        """Extract keywords based on category and content"""
        text_lower = text.lower()
        keywords = []
        
        # Add category-specific keywords
        if category in self.category_keywords:
            for keyword in self.category_keywords[category]:
                if keyword in text_lower:
                    keywords.append(keyword)
        
        # Add common legal terms
        common_terms = ['right', 'act', 'section', 'rule', 'regulation', 'court', 
                       'tribunal', 'complaint', 'appeal', 'penalty', 'compensation',
                       'notice', 'claim', 'procedure', 'application', 'authority']
        
        for term in common_terms:
            if term in text_lower:
                keywords.append(term)
        
        # Remove duplicates and limit
        unique_keywords = list(dict.fromkeys(keywords))
        return unique_keywords[:10]
    
    def extract_sections(self, text: str, act_name: str, category: str) -> List[Dict]:
        """Extract sections from legal text"""
        sections = []
        
        # Patterns for section detection
        patterns = [
            r'(?:Section|Sec\.|§)\s+(\d+[A-Za-z]*)\.?\s*(.*?)(?=(?:Section|Sec\.|§)\s+\d|Chapter|Schedule|$)',
            r'(\d+[A-Za-z]*)\.\s*(.*?)(?=\d+[A-Za-z]*\.|Chapter|$)',
            r'(?:Section|Sec\.)\s+(\d+[A-Za-z]*)\s*[-–]\s*(.*?)(?=(?:Section|Sec\.)\s+\d|$)',
        ]
        
        text_cleaned = re.sub(r'\n\s*\n', '\n', text)
        
        for pattern in patterns:
            matches = re.findall(pattern, text_cleaned, re.DOTALL | re.IGNORECASE)
            if matches:
                for section_num, content in matches[:20]:  # Limit to 20 sections per document
                    content_clean = re.sub(r'\s+', ' ', content).strip()
                    if len(content_clean) > 30:
                        sections.append({
                            'title': act_name,
                            'section': f"Section {section_num.strip()}",
                            'content': content_clean[:800],
                            'category': category,
                            'keywords': self.extract_keywords(content_clean, category),
                            'source': act_name
                        })
                break
        
        # If no sections found, create summary entry
        if not sections and len(text_cleaned) > 100:
            sections.append({
                'title': act_name,
                'section': 'Document Summary',
                'content': text_cleaned[:1500],
                'category': category,
                'keywords': self.extract_keywords(text_cleaned, category),
                'source': act_name
            })
        
        return sections
    
    def process_document(self, pdf_path: Path, category: str) -> bool:
        """Process a single document"""
        try:
            print(f"📄 Processing: {pdf_path.name} ({category})")
            
            # Extract text
            text = self.extract_text_from_pdf(pdf_path)
            if not text:
                return False
            
            # Get act name
            act_name = self.extract_act_name(text, pdf_path.stem)
            
            # Extract sections
            entries = self.extract_sections(text, act_name, category)
            
            if not entries:
                return False
            
            # Save with category in filename
            category_folder = self.output_folder / category
            category_folder.mkdir(exist_ok=True)
            
            output_name = f"{pdf_path.stem}.json"
            output_path = category_folder / output_name
            
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(entries, f, indent=2, ensure_ascii=False)
            
            print(f"   ✅ Created {len(entries)} entries")
            return True
            
        except Exception as e:
            print(f"   ❌ Error: {str(e)}")
            return False
    
    def scan_and_convert(self) -> None:
        """Scan all folders and convert documents"""
        print("📚 NyayBot Document Converter")
        print("=" * 60)
        
        # Find all PDF files in subfolders
        pdf_files = []
        for folder in self.input_folder.iterdir():
            if folder.is_dir():
                category = self.category_map.get(folder.name, folder.name.lower())
                for pdf in folder.glob("*.pdf"):
                    pdf_files.append((pdf, category))
        
        if not pdf_files:
            print(f"❌ No PDF files found in {self.input_folder}")
            return
        
        print(f"\n📊 Found {len(pdf_files)} PDF files in {len(set(cat for _, cat in pdf_files))} categories")
        print("-" * 60)
        
        # Process all files
        successful = 0
        for pdf_path, category in tqdm(pdf_files, desc="Converting"):
            if self.process_document(pdf_path, category):
                successful += 1
        
        print("-" * 60)
        print(f"✅ Successfully converted {successful}/{len(pdf_files)} documents")
        print(f"📁 JSON files saved in: {self.output_folder}")
    
    def generate_index(self) -> None:
        """Generate a JSON index of all documents"""
        index = []
        
        for category_folder in self.output_folder.iterdir():
            if category_folder.is_dir():
                category = category_folder.name
                json_files = list(category_folder.glob("*.json"))
                
                for json_file in json_files:
                    try:
                        with open(json_file, 'r', encoding='utf-8') as f:
                            data = json.load(f)
                        
                        index.append({
                            'category': category,
                            'filename': json_file.name,
                            'title': data[0]['title'] if data else json_file.stem,
                            'sections': len(data),
                            'path': str(json_file)
                        })
                    except:
                        pass
        
        # Save index
        index_path = self.output_folder / "document_index.json"
        with open(index_path, 'w', encoding='utf-8') as f:
            json.dump(index, f, indent=2, ensure_ascii=False)
        
        print(f"📋 Generated index with {len(index)} documents")

def main():
    # Create converter
    converter = NyayBotDocumentConverter(
        input_folder="documents",
        output_folder="data"
    )
    
    # Scan and convert
    converter.scan_and_convert()
    
    # Generate index
    converter.generate_index()
    
    print("\n" + "=" * 60)
    print("🎉 Conversion complete!")
    print("📁 Check your JSON files in: data/")

if __name__ == "__main__":
    main()