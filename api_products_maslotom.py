#!/usr/bin/env python3
"""
Combined API Parser for Maslotom.com
Creates Django fixture format file for MaslotomProductSiteParser model
"""

import requests
import json
import sys
import re
from pathlib import Path
from datetime import datetime
from time import sleep

# Configure encoding for Windows
sys.stdout.reconfigure(encoding='utf-8')

# Configuration
CATEGORY_URL = [
    {
        "батомчики-плиточки": "batomchiki-plitochki",
        "паста-том": "pasty-tom",
        "томбуча-кава": "tombucha-kava",
        "карамель і решта": "caramel-and-co",
    }
]

STATIC_CATEGORY_URL = "https://maslotom.com/api/index.php?route=api/category/getCategoryInfo&seo_path={}&lang=uk&limit=2000"
STATIC_PRODUCT_URL = "https://maslotom.com/api/index.php?route=api/product&product_seo={}&lang=uk&limit=2000"

class MaslotomAPIParser:
    def __init__(self):
        self.export_dir = Path("parsed_data")
        self.export_dir.mkdir(exist_ok=True)
        
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'application/json, text/plain, */*',
            'Accept-Language': 'uk-UA,uk;q=0.9,en;q=0.8',
            'Referer': 'https://maslotom.com/'
        })
        
        self.categories_data = []
        self.product_hrefs = []
        self.product_details = []
        self.final_products = []
        
    def safe_print(self, message):
        """Safe print function that handles encoding issues"""
        try:
            print(message)
        except UnicodeEncodeError:
            safe_message = message.encode('ascii', 'replace').decode('ascii')
            print(safe_message)
    
    def step1_get_categories(self):
        """Step 1: Get category data from API"""
        self.safe_print("=" * 60)
        self.safe_print("STEP 1: GETTING CATEGORIES FROM API")
        self.safe_print("=" * 60)
        
        for category_dict in CATEGORY_URL:
            for category_name, category_seo in category_dict.items():
                self.safe_print(f"Processing: {category_name}")
                
                try:
                    url = STATIC_CATEGORY_URL.format(category_seo)
                    response = self.session.get(url, timeout=30)
                    response.raise_for_status()
                    data = response.json()
                    
                    category_info = {
                        'category_name': category_name,
                        'category_seo': category_seo,
                        'api_url': url,
                        'timestamp': datetime.now().isoformat(),
                        'data': data
                    }
                    
                    self.categories_data.append(category_info)
                    self.safe_print(f"  ✓ Success")
                    
                except Exception as e:
                    self.safe_print(f"  ✗ Error: {e}")
                
                sleep(1)
        
        self.safe_print(f"\nStep 1 completed: {len(self.categories_data)} categories processed")
    
    def extract_hrefs_from_data(self, data):
        """Extract all href values from category data"""
        hrefs = []
        
        try:
            if 'categories' in data:
                for subcategory in data['categories']:
                    if 'products' in subcategory:
                        for product in subcategory['products']:
                            if 'href' in product and product['href']:
                                hrefs.append(product['href'])
                    subcategory_hrefs = self.extract_hrefs_from_data(subcategory)
                    hrefs.extend(subcategory_hrefs)
            
            if 'products' in data:
                for product in data['products']:
                    if 'href' in product and product['href']:
                        hrefs.append(product['href'])
            
            if 'items' in data:
                for item in data['items']:
                    if 'href' in item and item['href']:
                        hrefs.append(item['href'])
            
            if isinstance(data, list):
                for item in data:
                    if isinstance(item, dict):
                        if 'href' in item and item['href']:
                            hrefs.append(item['href'])
                        nested_hrefs = self.extract_hrefs_from_data(item)
                        hrefs.extend(nested_hrefs)
        
        except Exception as e:
            self.safe_print(f"    Error extracting hrefs: {e}")
        
        return hrefs
    
    def step2_extract_urls(self):
        """Step 2: Extract product URLs from category data"""
        self.safe_print("\n" + "=" * 60)
        self.safe_print("STEP 2: EXTRACTING PRODUCT URLs")
        self.safe_print("=" * 60)
        
        for category_data in self.categories_data:
            category_name = category_data['category_name']
            self.safe_print(f"Extracting from: {category_name}")
            
            if 'data' in category_data:
                hrefs = self.extract_hrefs_from_data(category_data['data'])
                self.product_hrefs.extend(hrefs)
                self.safe_print(f"  Found {len(hrefs)} products")
        
        self.product_hrefs = list(set(self.product_hrefs))
        self.safe_print(f"\nStep 2 completed: {len(self.product_hrefs)} unique product URLs extracted")
    
    def extract_product_data(self, data):
        """Extract only needed product fields"""
        if not data:
            return None
        
        needed_fields = [
            'breadcrumbs', 'gender', 'is_early', 'is_egg', 'product_category', 
            'product_category_id', 'href', 'product_id', 'meta_keyword', 
            'stock_status', 'notify', 'color', 'heading_title', 'name', 
            'product_review_name', 'description', 'image', 'thumb', 'images', 
            'bg_image', 'bg_mob_image', 'price', 'quantity', 'special', 
            'discount', 'special_val', 'price_val', 'show_box', 'has_box', 
            'options', 'merch', 'weight', 'minimum', 'review_status', 
            'priceValidUntil', 'review_guest', 'customer_name', 'review_total',
            'special', 'attributes'
        ]
        
        extracted_data = {}
        for field in needed_fields:
            if field in data:
                extracted_data[field] = data[field]
        
        return extracted_data
    
    def step3_get_product_details(self):
        """Step 3: Get detailed product information"""
        self.safe_print("\n" + "=" * 60)
        self.safe_print("STEP 3: GETTING PRODUCT DETAILS")
        self.safe_print("=" * 60)
        
        success_count = 0
        error_count = 0
        
        for i, href in enumerate(self.product_hrefs, 1):
            self.safe_print(f"[{i}/{len(self.product_hrefs)}] Processing: {href}")
            
            try:
                api_url = STATIC_PRODUCT_URL.format(href)
                response = self.session.get(api_url, timeout=30)
                response.raise_for_status()
                data = response.json()
                
                extracted_data = self.extract_product_data(data)
                
                if extracted_data:
                    product_info = {
                        'href': href,
                        'url': f"https://maslotom.com/product/{href}",
                        'api_url': api_url,
                        'timestamp': datetime.now().isoformat(),
                        'data': extracted_data
                    }
                    
                    self.product_details.append(product_info)
                    success_count += 1
                    self.safe_print(f"  ✓ Success")
                else:
                    error_count += 1
                    self.safe_print(f"  ✗ No data extracted")
                
                sleep(0.5)
                
            except Exception as e:
                error_count += 1
                self.safe_print(f"  ✗ Error: {e}")
        
        self.safe_print(f"\nStep 3 completed: {success_count} successful, {error_count} failed")
    
    def clean_text(self, text):
        """Clean text from HTML, nbsp, and unwanted phrases"""
        if not text:
            return ""
        
        text = re.sub(r'<[^>]*>', '', text)
        
        text = text.replace("&nbsp;", " ").replace("nbsp", " ")
        
        text = re.sub(r"\s{2,}", " ", text)
        
        text = re.sub(r"[.,]{2,}", ".", text)
        
        text = text.strip(" ,.")
        
        return text.strip()
    
    def extract_kbju_from_description(self, description):
        """Extract KBJU from description"""
        if not description:
            return ""
        return self.clean_text(description)
    
    def extract_composition_from_meta_keyword(self, meta_keyword):
        """Extract composition from meta_keyword"""
        if not meta_keyword:
            return ""
        return self.clean_text(meta_keyword)
    
    def extract_volume_from_options(self, options, weight, kbju):
        """Extract volume from options"""
        if not options:
            return weight
        
        volume = weight
        
        for option in options:
            if 'product_option_value' in option and option['product_option_value']:
                for value in option['product_option_value']:
                    if 'name' in value:
                        option_name = value['name']
                        number_match = re.search(r'(\d+)', option_name)
                        if number_match:
                            number = number_match.group(1)
                            
                            if 'pc' in option_name.lower():
                                volume = f"{number} шт"
                            elif option.get('name') == 'Об\'єм':
                                if option_name.isdigit():
                                    if kbju and 'мл' in kbju.lower():
                                        volume = f"{number}мл"
                                    else:
                                        volume = f"{number}г"
                                else:
                                    volume = option_name
                            else:
                                if kbju and 'мл' in kbju.lower():
                                    volume = f"{number}мл"
                                else:
                                    volume = f"{number}г"
        
        return volume
    
    def step4_extract_final_fields(self):
        """Step 4: Extract final fields for Django model"""
        self.safe_print("\n" + "=" * 60)
        self.safe_print("STEP 4: EXTRACTING FINAL FIELDS")
        self.safe_print("=" * 60)
        
        for product in self.product_details:
            if not product['data']:
                continue
            
            product_data = product['data']
            kbju = self.extract_kbju_from_description(product_data.get('description', ''))
            weight = product_data.get('weight', '')
            options = product_data.get('options', [])
            attributes = product_data.get('attributes', [])

            raw_composition = attributes[0].get('text', '') if attributes else kbju
            cleaned_composition = self.clean_text(raw_composition)

            extracted_product = {
                'url': f"https://maslotom.com/product/{product_data.get('href', '')}",
                'name': product_data.get('name', ''),
                'kbju': kbju if attributes else '',
                'volume': self.extract_volume_from_options(options, weight, kbju),
                'composition': cleaned_composition,
                'price': product_data.get("price"),
                'discount': product_data.get("special") if product_data.get("special") else ""
            }
            
            self.final_products.append(extracted_product)
        
        self.safe_print(f"Step 4 completed: {len(self.final_products)} products processed")
    
    def create_django_fixture(self):
        """Create Django fixture format file"""
        self.safe_print("\n" + "=" * 60)
        self.safe_print("CREATING DJANGO FIXTURE FILE")
        self.safe_print("=" * 60)
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # Create Django fixture format
        django_fixture = []
        
        for product in self.final_products:
            if not product.get('url'):
                continue
                
            fixture_entry = {
                "model": "main.maslotomproductsiteparser",
                "pk": product['url'],
                "fields": {
                    "url": product['url'],
                    "name": product['name'],
                    "kbju": product['kbju'],
                    "volume": product['volume'],
                    "composition": product['composition'],
                    "price": product["price"],
                    "discount": product["discount"]
                }
            }
            django_fixture.append(fixture_entry)
        
        # Save Django fixture file
        output_file = self.export_dir / f"maslotom_products_django_{timestamp}.json"
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(django_fixture, f, ensure_ascii=False, indent=2)
        
        self.safe_print(f"Django fixture created: {output_file}")
        self.safe_print(f"Total products in fixture: {len(django_fixture)}")
        
        return output_file
    
    def run(self):
        """Run the complete parsing process"""
        self.safe_print("=" * 60)
        self.safe_print("MASLOTOM.COM API PARSER - DJANGO FIXTURE")
        self.safe_print("=" * 60)
        self.safe_print(f"Start time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        
        # Step 1: Get categories
        self.step1_get_categories()
        
        # Step 2: Extract URLs
        self.step2_extract_urls()
        
        # Step 3: Get product details
        self.step3_get_product_details()
        
        # Step 4: Extract final fields
        self.step4_extract_final_fields()
        
        # Create Django fixture
        output_file = self.create_django_fixture()
        
        # Final summary
        self.safe_print("\n" + "=" * 60)
        self.safe_print("PARSING COMPLETED SUCCESSFULLY!")
        self.safe_print("=" * 60)
        self.safe_print(f"Categories processed: {len(self.categories_data)}")
        self.safe_print(f"Product URLs extracted: {len(self.product_hrefs)}")
        self.safe_print(f"Product details obtained: {len(self.product_details)}")
        self.safe_print(f"Final products processed: {len(self.final_products)}")
        self.safe_print(f"Django fixture file: {output_file}")
        self.safe_print("=" * 60)

def run_maslotom_parser():
    """Function to be called by scheduler"""
    from main.logger_settings import logger
    from main.models import MaslotomProductSiteParser
    
    logger.info("Starting scheduled Maslotom parser...")
    try:
        parser = MaslotomAPIParser()
        parser.run()
        logger.info("Maslotom parser completed successfully!")
    except Exception as e:
        logger.error(f"Maslotom parser failed: {e}")
        logger.exception("Full error details:")

if __name__ == "__main__":
    run_maslotom_parser()
