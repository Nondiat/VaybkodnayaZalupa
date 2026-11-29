<!-- Source: https://plugins.exteragram.app/docs/hook-utils -->

# Hook Utilities (Reflection)

A set of utility functions for performing Java reflection, allowing you to find classes and access or modify private fields and methods.

The `hook_utils.py` module provides essential tools for interacting with the underlying Java code of the application via reflection. This is particularly useful for advanced Xposed hooking when you need to access non-public members of a class.

Use with Caution

Reflection is a powerful but fragile technique. It can break if the underlying application code changes. Always include error handling (e.g., `try-except` blocks) when using these functions and check for `None` return values.

## `find_class(class_name: str)`

Safely finds a Java class by its fully qualified name and returns its Python class proxy.

- `class_name`: The full name of the class, including the package (e.g., `"org.telegram.ui.ActionBar.ActionBar"`).

- Returns: The class proxy if found, otherwise `None`.

Use the proxy to call static methods, read static fields and create instances. It is not a `java.lang.Class`:
for reflection (`getDeclaredMethod`, `getDeclaredField`, ...) use `get_method`,
`get_field` or `java_class`.

### Example

```python
from hook_utils import find_class
 
AndroidUtilities = find_class("org.telegram.messenger.AndroidUtilities")
if AndroidUtilities:
    padding = AndroidUtilities.dp(16)
```

## `java_class(clazz)`

Returns the `java.lang.Class` for a class.

- `clazz`: One of:

a fully qualified name: `"org.telegram.ui.ActionBar.ActionBar"`; nested classes use `$`: `"org.telegram.tgnet.TLRPC$User"`;

- a primitive name: `"int"`, `"boolean"`, `"long"`, ...;

- an array: `"int[]"`, `"java.lang.String[][]"`, or a JVM name such as `"[Z"`;

- a `find_class(...)` result or a `java.lang.Class`.

- Returns: The `java.lang.Class`, or `None` if the class cannot be found.

Names are resolved with the app class loader, so app classes are found even from code running outside the app's own
classes.

## `get_method(clazz, method_name, *param_types)`

Finds a method declared in the class or one of its superclasses and makes it accessible.

- `clazz`: Anything `java_class` accepts.

- `method_name`: The method name.

- `param_types`: The parameter types in declaration order; each accepts anything `java_class` accepts.

- Returns: A `java.lang.reflect.Method`, or `None` if it does not exist (the reason is logged).

### Example

```python
from hook_utils import get_method
 
set_title = get_method("org.telegram.ui.ActionBar.ActionBar", "setTitle", "java.lang.CharSequence")
 
format_user_status = get_method(
    "org.telegram.messenger.LocaleController", "formatUserStatus",
    "int", "org.telegram.tgnet.TLRPC$User", "boolean[]", "boolean[]", "boolean[]",
)
```

## `get_constructor(clazz, *param_types)`

Finds a constructor of the class and makes it accessible.

- `clazz`: Anything `java_class` accepts.

- `param_types`: The parameter types; each accepts anything `java_class` accepts.

- Returns: A `java.lang.reflect.Constructor`, or `None`.

```python
from hook_utils import get_constructor
 
action_bar_constructor = get_constructor("org.telegram.ui.ActionBar.ActionBar", "android.content.Context")
```

## `get_field(clazz, field_name)`

Finds a field declared in the class or one of its superclasses and makes it accessible.

- `clazz`: Anything `java_class` accepts.

- `field_name`: The field name.

- Returns: A `java.lang.reflect.Field`, or `None`.

```python
from hook_utils import get_field
 
views = get_field("org.telegram.tgnet.TLRPC$Message", "views")
```

## `get_private_field(obj: JavaObject, field_name: str)`

Accesses and retrieves the value of a private (or public) instance field from a given object. It searches the entire class hierarchy.

- `obj`: The Java object instance from which to get the field.

- `field_name`: The name of the field to access.

- Returns: The value of the field if found, otherwise `None`.

### Example

Assuming `chatActivity` is an instance of `org.telegram.ui.ChatActivity`.

```python
from hook_utils import get_private_field
 
# Get the value of the private 'chatListView' field from a ChatActivity instance
chat_list_view = get_private_field(chatActivity, "chatListView")
 
if chat_list_view:
    self.logger.info("Successfully accessed chatListView.")
```

## `set_private_field(obj: JavaObject, field_name: str, new_value: Any)`

Modifies the value of a private (or public) instance field on a given object.

- `obj`: The Java object instance to modify.

- `field_name`: The name of the field to modify.

- `new_value`: The new value to assign to the field.

- Returns: `True` if the field was set successfully, `False` otherwise.

### Example

```python
from hook_utils import set_private_field
 
# Change the value of a 'verified' field on a user object
user_object = ...
success = set_private_field(user_object, "verified", True)
 
if success:
    self.logger.info("User is now verified!")
```

## `get_static_private_field(clazz: JavaClass, field_name: str)`

Accesses and retrieves the value of a `static` private (or public) field from a given class.

- `clazz`: The class, as returned by `find_class`. A `java.lang.Class` object works too.

- `field_name`: The name of the static field.

- Returns: The value of the field if found, otherwise `None`.

### Example

```python
from hook_utils import find_class, get_static_private_field
 
# Get the static 'configLoaded' field from ExteraConfig
ExteraConfigClass = find_class("com.exteragram.messenger.ExteraConfig")
if ExteraConfigClass:
    config_loaded = get_static_private_field(ExteraConfigClass, "configLoaded")
    self.logger.info(f"Config loaded: {config_loaded}")
```

## `set_static_private_field(clazz: JavaClass, field_name: str, new_value: Any)`

Modifies the value of a `static` private (or public) field on a given class.

- `clazz`: The class, as returned by `find_class`. A `java.lang.Class` object works too.

- `field_name`: The name of the static field to modify.

- `new_value`: The new value to assign.

- Returns: `True` if successful, `False` otherwise.

### Example

```python
from hook_utils import find_class, set_static_private_field
 
# Modify a static configuration flag
BuildVarsClass = find_class("org.telegram.messenger.BuildVars")
if BuildVarsClass:
    success = set_static_private_field(BuildVarsClass, "DEBUG_VERSION", True)
    if success:
        self.logger.info("DEBUG_VERSION has been enabled.")
```

Previous

Text Formatting

Next

File Utilities
