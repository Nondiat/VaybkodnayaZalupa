<!-- Source: https://plugins.exteragram.app/docs/xposed-hooking -->

# Xposed Method Hooking

Hook Java methods and constructors from Python plugins using MethodHook, MethodReplacement, BaseHook, and filters.

## Introduction

Xposed-style method hooking lets your plugin intercept method calls inside the app, modify arguments, inspect or replace return values, or skip the original implementation entirely.

This is one of the most powerful parts of the plugin SDK, and also one of the easiest to misuse, so it is worth being explicit about the available styles.

To change a single call, field access, string literal or return value inside one method instead of the whole method, see Partial Hooks.

## Hook Handler Styles

You can provide hook logic in three ways.

### 1. `MethodHook`

Use `MethodHook` when you want `before_hooked_method(...)` and/or `after_hooked_method(...)`.

```python
from base_plugin import MethodHook
 
 
class TitleLoggerHook(MethodHook):
    def before_hooked_method(self, param):
        title = param.args[0]
        print(f"ActionBar title is about to become: {title}")
 
    def after_hooked_method(self, param):
        print(f"Method finished with result: {param.getResult()}")
```

### 2. `MethodReplacement`

Use `MethodReplacement` when you want to fully replace the original Java method.

```python
from base_plugin import MethodReplacement
 
 
class TitleReplacer(MethodReplacement):
    def replace_hooked_method(self, param):
        print("Original method was replaced.")
        return None
```

### 3. Functional hooks or `BaseHook`

For simpler cases, you can skip creating a full class and pass `before=` and/or `after=` directly:

```python
self.hook_method(
    some_method,
    before=lambda param: self.logger.info("Method is about to run!"),
    after=lambda param: self.logger.info(f"Method finished with result: {param.getResult()}"),
)
```

Internally the SDK wraps that style into `BaseHook`, which is a small helper subclass of `MethodHook`.

## The `param` Object

All hook callbacks receive `de.robv.android.xposed.XC_MethodHook.MethodHookParam`.

The most useful fields and methods are:

- `param.thisObject`: instance on which the method was called, or `None` for static methods

- `param.args`: method argument array; you can read and modify it

- `param.method`: the hooked `Method` or `Constructor`

- `param.getResult()`: return value of the original method, available after execution

- `param.setResult(value)`: sets a result manually

If you call `param.setResult(...)` inside `before_hooked_method(...)`, the original method is skipped.

```python
def before_hooked_method(self, param):
    if param.args[0] == "blocked":
        param.setResult(None)
```

## Filters

Filters decide whether your hook callback should run at all.

You can use them in two styles:

- `@hook_filters(...)` on class-based hook methods

- `before_filters=[...]` and `after_filters=[...]` for functional hooks

```python
from base_plugin import HookFilter
 
 
self.hook_method(
    some_method,
    before=lambda p: self.logger.info("Arg 0 is null!"),
    before_filters=[HookFilter.ArgumentIsNull(0)],
)
```

### Available `HookFilter` helpers

- `HookFilter.RESULT_IS_NULL`

- `HookFilter.RESULT_IS_TRUE`

- `HookFilter.RESULT_IS_FALSE`

- `HookFilter.RESULT_NOT_NULL`

- `HookFilter.ResultIsInstanceOf(clazz)`

- `HookFilter.ResultEqual(value)`

- `HookFilter.ResultNotEqual(value)`

- `HookFilter.ArgumentIsNull(index)`

- `HookFilter.ArgumentNotNull(index)`

- `HookFilter.ArgumentIsFalse(index)`

- `HookFilter.ArgumentIsTrue(index)`

- `HookFilter.ArgumentIsInstanceOf(index, clazz)`

- `HookFilter.ArgumentEqual(index, value)`

- `HookFilter.ArgumentNotEqual(index, value)`

- `HookFilter.Condition(condition, object=None)`

- `HookFilter.Or(*filters)`

### Class-based filter example

```python
from base_plugin import HookFilter, MethodHook, hook_filters
 
 
class ExampleHook(MethodHook):
    # Run only if the first argument is null.
    @hook_filters(HookFilter.ArgumentIsNull(0))
    def before_hooked_method(self, param):
        ...
 
    # Run only if the original result is not null.
    @hook_filters(HookFilter.RESULT_NOT_NULL)
    def after_hooked_method(self, param):
        ...
```

### MVEL condition filter example

```python
from base_plugin import HookFilter, MethodHook, hook_filters
 
 
class ConditionalHook(MethodHook):
    @hook_filters(
        HookFilter.Condition(
            "param.args[0] == object || this instanceof android.view.View",
            object=500,
        )
    )
    def before_hooked_method(self, param):
        ...
```

## The Hooking Process

### 1. Find the target method or constructor

Use the reflection helpers from `hook_utils`. They take class names as strings, resolve
parameter types, search superclasses and make the member accessible.

```python
from hook_utils import get_constructor, get_method
 
 
# Example method: public void setTitle(CharSequence title)
set_title_method = get_method("org.telegram.ui.ActionBar.ActionBar", "setTitle", "java.lang.CharSequence")
if set_title_method is None:
    return
 
 
# Example constructor: public ActionBar(Context context)
action_bar_constructor = get_constructor("org.telegram.ui.ActionBar.ActionBar", "android.content.Context")
```

Parameter types are fully qualified names (`"org.telegram.tgnet.TLRPC$User"` for nested classes), primitive names
(`"int"`, `"boolean"`) or arrays (`"int[]"`). Class objects work too.

`find_class(...)` is not a `java.lang.Class`

`find_class(...)` returns a Python class proxy. Use it for static calls and for creating instances. Calling
`getDeclaredMethod(...)` on it may fail with `AttributeError`; use `get_method(...)`, `get_field(...)` or
`java_class(...)` instead.

### 2. Implement the hook handler

```python
from base_plugin import MethodHook, MethodReplacement
 
 
class TitleLoggerHook(MethodHook):
    def __init__(self, plugin):
        self.plugin = plugin
 
    def before_hooked_method(self, param):
        title = param.args[0]
        self.plugin.log(f"ActionBar title is being set to: {title}")
        param.args[0] = f"[Hooked] {title}"
 
    def after_hooked_method(self, param):
        self.plugin.log("ActionBar title has been set.")
 
 
class TitleReplacer(MethodReplacement):
    def __init__(self, plugin):
        self.plugin = plugin
 
    def replace_hooked_method(self, param):
        self.plugin.log("ActionBar.setTitle() was replaced.")
        return None
```

### 3. Apply the hook

```python
set_title_method = get_method("org.telegram.ui.ActionBar.ActionBar", "setTitle", "java.lang.CharSequence")
 
handler_instance = TitleLoggerHook(self)
self.unhook_obj = self.hook_method(set_title_method, handler_instance, priority=10)
 
if self.unhook_obj:
    self.logger.info("Successfully hooked ActionBar.setTitle()")
```

Hooks are removed automatically when your plugin unloads, but you can also unhook manually.

### 4. Hook all methods or all constructors

```python
MyViewClass = find_class("com.example.MyCustomView")
unhook_list = self.hook_all_methods(MyViewClass, "onMeasure", TitleLoggerHook(self))
 
if unhook_list:
    self.logger.info(f"Successfully hooked {len(unhook_list)} onMeasure overload(s).")
```

Or:

```python
SomeClass = find_class("com.example.SomeClass")
constructor_unhooks = self.hook_all_constructors(SomeClass, TitleLoggerHook(self))
```

### 5. Manual unhooking

```python
if self.unhook_obj:
    self.unhook_method(self.unhook_obj)
    self.unhook_obj = None
```

If you used `hook_all_methods(...)` or `hook_all_constructors(...)`, iterate over the returned list and unhook each item.

## Practical Examples

### Example 1: modify arguments before the call

```python
from base_plugin import MethodHook
from hook_utils import get_method
 
 
class ToastHook(MethodHook):
    def before_hooked_method(self, param):
        # Method signature: makeText(Context context, CharSequence text, int duration)
        original_text = param.args[1]
        param.args[1] = f"(Plugin) {original_text}"
 
 
make_text_method = get_method(
    "android.widget.Toast", "makeText", "android.content.Context", "java.lang.CharSequence", "int"
)
self.hook_method(make_text_method, ToastHook())
```

### Example 2: change the return value after the call

```python
from base_plugin import MethodHook
from hook_utils import get_method
 
 
class BuildVarsHook(MethodHook):
    def __init__(self, plugin):
        self.plugin = plugin
 
    def after_hooked_method(self, param):
        original_result = param.getResult()
        self.plugin.log(f"Original result: {original_result}")
        param.setResult(False)
 
 
is_main_app_method = get_method("org.telegram.messenger.BuildVars", "isMainApp")
self.hook_method(is_main_app_method, BuildVarsHook(self))
```

### Example 3: skip the original call in `before_hooked_method`

```python
from base_plugin import MethodHook
from hook_utils import get_method
 
 
class FormatFileSizeHook(MethodHook):
    def before_hooked_method(self, param):
        size = param.args[0]
 
        if size 

### Example 4: fully replace a method

```python
from base_plugin import MethodReplacement
from hook_utils import get_method
 
 
class NoOpLogger(MethodReplacement):
    def replace_hooked_method(self, param):
        # Original method is never called.
        return None
 
 
log_method = get_method("org.telegram.messenger.FileLog", "d", "java.lang.String")
self.hook_method(log_method, NoOpLogger())
```

Return values in `MethodReplacement`

Your `replace_hooked_method(...)` becomes the whole implementation.
Return a value compatible with the original Java method:

- `None` for `void`

- Python `bool` / `int` / `float` for primitive Java returns

- compatible Java or Python object for reference returns

Previous

Class Proxy

Next

Partial Hooks
