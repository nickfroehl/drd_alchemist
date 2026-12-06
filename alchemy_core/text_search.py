"""Small user-text query language over permitted catalog labels.

Whitespace implies AND; explicit AND/OR/NOT are case-insensitive keywords.
Precedence: NOT > AND > OR. Quotes make a literal phrase (including keywords),
parentheses group expressions. No regex, SQL, eval, hidden name lookup, or I/O.
Fuzzy matching allows one character insertion/deletion/substitution/transposition
per unquoted word of length >= 4, against complete label words. Literal substring
matches are always accepted; quoted phrases remain exact even when fuzzy=True.
"""
from dataclasses import dataclass, field
import re
import unicodedata


class TextQueryError(ValueError):
    """Invalid or oversized text syntax, suitable for a user-facing message."""


def _normalize(text, *, preserve_whitespace=False):
    normalized=unicodedata.normalize('NFKC',text).casefold()
    return normalized if preserve_whitespace else ' '.join(normalized.split())


def _tokens(source):
    if not isinstance(source,str):
        raise TypeError('query must be text')
    if len(source)>2048:
        raise TextQueryError('Query is too long (maximum 2048 characters)')
    result=[]
    i=0
    while i<len(source):
        if source[i].isspace():
            i+=1
            continue
        if source[i] in '()':
            result.append((source[i],source[i]));i+=1
        elif source[i]=='"':
            i+=1; value=[]
            while i<len(source) and source[i]!='"':
                if source[i]=='\\':
                    i+=1
                    if i>=len(source) or source[i] not in ('"','\\'):
                        raise TextQueryError('Inside quotes, escape only quotes or backslashes')
                value.append(source[i]);i+=1
            if i==len(source):raise TextQueryError('Unclosed quoted phrase')
            i+=1
            phrase=_normalize(''.join(value),preserve_whitespace=True)
            if not phrase:raise TextQueryError('Quoted phrases must not be empty')
            result.append(('PHRASE',phrase))
        else:
            start=i
            while i<len(source) and not source[i].isspace() and source[i] not in '()"':i+=1
            value=_normalize(source[start:i])
            kind=value.upper() if value.upper() in ('AND','OR','NOT') else 'WORD'
            result.append((kind,value))
        if len(result)>256:raise TextQueryError('Too many query tokens (maximum 256)')
    return result


class _Parser:
    def __init__(self,tokens):self.tokens=tokens;self.pos=0;self.depth=0
    def peek(self):return self.tokens[self.pos][0] if self.pos<len(self.tokens) else None
    def pop(self):
        token=self.tokens[self.pos];self.pos+=1;return token
    def parse(self):
        if not self.tokens:return ('TRUE',)
        tree=self.disjunction()
        if self.peek() is not None:raise TextQueryError('Unexpected token or closing parenthesis')
        return tree
    def disjunction(self):
        tree=self.conjunction()
        while self.peek()=='OR':
            self.pop();tree=('OR',tree,self.conjunction())
        return tree
    def conjunction(self):
        tree=self.unary()
        while self.peek()=='AND' or self.peek() in ('WORD','PHRASE','NOT','('):
            if self.peek()=='AND':self.pop()
            tree=('AND',tree,self.unary())
        return tree
    def unary(self):
        self.depth+=1
        if self.depth>32:raise TextQueryError('Query nesting is too deep (maximum 32)')
        try:
            kind=self.peek()
            if kind=='NOT':self.pop();return ('NOT',self.unary())
            if kind=='(':
                self.pop();tree=self.disjunction()
                if self.peek()!=')':raise TextQueryError('Missing closing parenthesis')
                self.pop();return tree
            if kind in ('WORD','PHRASE'):return self.pop()
            raise TextQueryError('Expected a word, quoted phrase, NOT, or parenthesized expression')
        finally:self.depth-=1


def _one_edit(a,b):
    """Bounded Damerau-Levenshtein distance <= 1, including swapped neighbors."""
    if a==b:return True
    if abs(len(a)-len(b))>1:return False
    if len(a)==len(b):
        diffs=[i for i,(x,y) in enumerate(zip(a,b)) if x!=y]
        return len(diffs)==1 or (len(diffs)==2 and diffs[1]==diffs[0]+1
            and a[diffs[0]]==b[diffs[1]] and a[diffs[1]]==b[diffs[0]])
    if len(a)>len(b):a,b=b,a
    for i,(x,y) in enumerate(zip(a,b)):
        if x!=y:return a[i:]==b[i+1:]
    return True


@dataclass(frozen=True)
class TextQuery:
    """Compile once and reuse for labels. Empty input matches every label.

    Normalization uses Unicode NFKC + casefold. Quoted whitespace is significant,
    including leading/trailing/repeated spaces; unquoted whitespace separates
    terms. Terms/phrases are literal substrings, not patterns. Fuzzy short words are
    deliberately disabled to avoid broad noisy matches. No relevance ranking is
    implied. Syntax errors raise TextQueryError; non-bool fuzzy raises TypeError.
    """
    source: str
    fuzzy: bool = False
    _tree: tuple = field(init=False,repr=False)

    def __post_init__(self):
        if type(self.fuzzy) is not bool:raise TypeError('fuzzy must be a bool')
        object.__setattr__(self,'_tree',_Parser(_tokens(self.source)).parse())

    def term_matches(self, kind, term, label, *, exact=False):
        """Match a parsed WORD or PHRASE against one label."""
        if not isinstance(label,str):raise TypeError('label must be text')
        text=_normalize(label,preserve_whitespace=True)
        return term == text if exact else self._term_matches(kind,term,text,re.findall(r'\w+',text) if self.fuzzy else ())

    def _term_matches(self,kind,term,text,words):
        return term in text or (kind=='WORD' and self.fuzzy and len(term)>=4 and term.isalnum()
            and any(_one_edit(term,word) for word in words))

    def bind(self, *, term, true, conjunction, disjunction, negation):
        """Resolve normalized terms and fold into another representation.

        Conjunction and disjunction receive a thunk for their right operand,
        so a label evaluator can short circuit without a separate AST walker.
        """
        def visit(node):
            kind=node[0]
            if kind=='TRUE':return true
            if kind=='NOT':return negation(visit(node[1]))
            if kind=='AND':return conjunction(visit(node[1]),lambda:visit(node[2]))
            if kind=='OR':return disjunction(visit(node[1]),lambda:visit(node[2]))
            return term(kind,node[1])
        return visit(self._tree)

    def matches(self,label):
        if not isinstance(label,str):raise TypeError('label must be text')
        text=_normalize(label,preserve_whitespace=True)
        words=re.findall(r'\w+',text) if self.fuzzy else ()
        return self.bind(term=lambda kind,term:self._term_matches(kind,term,text,words),true=True,
                         conjunction=lambda a,b:a and b(),disjunction=lambda a,b:a or b(),negation=lambda a:not a)


def _compile(query,fuzzy):
    if type(fuzzy) is not bool:raise TypeError('fuzzy must be a bool')
    if isinstance(query,TextQuery):
        if fuzzy:raise ValueError('Pass fuzzy in TextQuery, not again at execution')
        return query
    return TextQuery(query,fuzzy=fuzzy)


def search_effects(view,query,*,fuzzy=False):
    """Disclosed effect summaries matching a single name; no opaque name inference.

    Empty input returns all named summaries, not anonymous groups. ingredient_count
    is the view's disclosed occurrence count, not all equivalent unknown members.
    """
    from alchemy_core.catalog_access import CatalogView
    if not isinstance(view,CatalogView):raise TypeError('view must be a CatalogView')
    compiled=_compile(query,fuzzy)
    return tuple(sorted((e for e in view.effects() if e.name is not None and compiled.matches(e.name)),
                        key=lambda e:(_normalize(e.name),e.effect_id or '',e.match_id)))


def search_ingredients_by_effect(view,query,*,fuzzy=False):
    """Ingredients with at least one disclosed effect NAME satisfying the query.

    Entire query must hold on the same effect name. In particular, 'resist shock'
    does not combine Resist Fire on slot 1 with Shock Damage on slot 2. NOT here
    is per-name text negation, not absence of an effect from the ingredient. Use
    effect_queries.Not for visible ingredient-membership complement instead.
    """
    effects=search_effects(view,query,fuzzy=fuzzy)
    labels={(e.match_id,e.effect_id,e.name) for e in effects}
    ids={m.ingredient_id for m in view.memberships() if (m.match_id,m.effect_id,m.name) in labels}
    return tuple(sorted((i for i in view.ingredients() if i.ingredient_id in ids),
                        key=lambda i:(_normalize(i.name),i.ingredient_id)))


def search_ingredient_names(view,query,*,fuzzy=False):
    """Visible ingredient display names satisfying the query (not effect names)."""
    from alchemy_core.catalog_access import CatalogView
    if not isinstance(view,CatalogView):raise TypeError('view must be a CatalogView')
    compiled=_compile(query,fuzzy)
    return tuple(sorted((i for i in view.ingredients() if compiled.matches(i.name)),
                        key=lambda i:(_normalize(i.name),i.ingredient_id)))
