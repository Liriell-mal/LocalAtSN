"""Pure synthetic-test helper extracted from the private development harness."""
import re

def corrected_allocation_present(text):
    """Narrow fixture smoke check, not a general semantic/number evaluator."""
    compact = re.sub(r'(?<=\d)[\s\u00a0\u202f]+(?=\d)', '', text)
    if re.search(r'(?<![\d,])82,?731(?![\d,])', compact):
        return True
    words = re.sub(r'[\s\-\u2010-\u2015]+', ' ', text.casefold())
    return ('quatre vingt deux mille sept cent trente et un euros' in words or
            bool(re.search(r'\beighty two thousand seven hundred (?:and )?thirty one euros\b', words)))
