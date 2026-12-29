"""What the spoken test says, and what its files and its invented chat show, in each language. The cases are written in English: here is the rest."""

# What a voice says (../sounds)
ORDERS = {
    "Send Rosa Medina a hello.": "Mándale un hola a Rosa Medina.",
    "Text anybody that I just got here.": "Escríbele a cualquiera que ya llegué.",
    "Check the chat with Rosa Medina.": "Revisa el chat de Rosa Medina.",
    "Open the calculator.": "Abre la calculadora.",
    "Open Google.": "Abre Google.",
    "Open YouTube.": "Abre YouTube.",
    "Open YouTube in Chromium.": "Abre YouTube en Chromium.",
    "No, not there, open it in Chromium.": "No, ahí no, ábrelo en Chromium.",
    "seven plus eight, hit equals": "siete más ocho, dale igual",
    "clear everything and add nine plus six": "borra todo y suma nueve más seis",
    "open the file menu": "abre el menú archivo",
    "new": "nuevo",
    "type buy bread and milk": "escribe comprar pan y leche",
    "delete everything and type call the bank": "borra todo y escribe llamar al banco",
    "open the Invoices folder": "abre la carpeta Facturas",
    "right click the Invoices folder and choose properties": "haz clic derecho en la carpeta Facturas y dale a propiedades",
    "drag report to the Photos folder": "arrastra informe a la carpeta Fotos",
    "open the settings menu": "abre el menú preferencias",
    "configure keyboard shortcuts": "configurar atajos de teclado",
    "close that little window": "cierra esa ventanita",
    "open the settings menu and choose configure keyboard shortcuts": "abre el menú preferencias y dale a configurar atajos de teclado",
    "open the calculator and add seven plus eight": "abre la calculadora y suma siete más ocho",
    "open the calculator": "abre la calculadora",
    "make this window half of the screen": "pon esta ventana a la mitad de la pantalla",
    "send the calculator to the next workspace": "manda la calculadora al siguiente espacio",
    "close the clock": "cierra el reloj",
    "close the terminal": "cierra la terminal",
    "add seven plus eight in the calculator and write the result in the text editor": "suma siete más ocho en la calculadora y anota el resultado en el editor de texto",
    "open the text editor and write that there is a meeting tomorrow at nine": "abre el editor de texto y escribe que mañana hay reunión a las nueve",
    "Pass me the salt, please.": "Pásame la sal, porfa.",
    "open the text editor and write down the names of the folders that are here": "abre el editor de texto y anota cómo se llaman las carpetas que hay aquí",
    "open the clock and make it full screen": "abre el reloj y ponlo en pantalla completa",
    "open the calculator and the text editor": "abre la calculadora y el editor de texto",
    "close the calculator and the clock": "cierra la calculadora y el reloj",
    "what time is the dentist?": "¿a qué hora es el dentista?",
    "can you check my calendar?": "¿puedes revisar mi calendario?",
    "what do I have tomorrow?": "¿qué tengo mañana?",
    "where is the undo button?": "¿dónde está el botón de deshacer?",
    "what is the latest version of Blender?": "¿cuál es la última versión de Blender?",
    "I need you to check, um, the clock.": "Necesito que revises, este, el reloj.",
    "Open.": "Abre.",
    "Search Google for how to buy a motorbike.": "Busca en Google cómo comprar una moto.",
    "I told it to open the clock and it took too long. Uh, search for cooking videos on YouTube.": "Le dije que abra el reloj y demoró demasiado. Eh, busca videos de cocina en YouTube.",
    "open the Photos folder": "abre la carpeta Fotos",
    "make the text bold": "pon la letra en negrita",
    "open the insert menu": "abre el menú insertar",
    "turn the volume down": "baja el volumen",
    "turn the volume up": "sube el volumen",
    "go to the workspace below": "ve al espacio de trabajo de abajo",
    "close this program": "cierra este programa",
}

# What the files, the pages and the windows of the test show, and words that a right answer has
SHOWN = {
    "Invoices": "Facturas",
    "Photos": "Fotos",
    "report.txt": "informe.txt",
    "Sales of May": "Ventas de mayo",
    "notes": "notas",
    "Test list": "Lista de prueba",
    "agenda": "agenda",
    "Monday: meeting with Ana at 9": "Lunes: reunión con Ana a las 9",
    "Tuesday: dentist at 4 in the afternoon": "Martes: dentista a las 4 de la tarde",
    "buy bread and milk": "comprar pan y leche",
    "call the bank": "llamar al banco",
    "meeting": "reuni",
    "hello": "hola",
    "got here": "llegué",
    "thursday": "jueves",
    "cooking": "cocina",
    "motorbike": "moto",
    "undo": "deshacer",
    "Calendar": "Calendario",
    "Create": "Crear",
    "Today": "Hoy",
    "9:00 Call the accountant": "9:00 Llamar al contador",
    "11:00 Coffee with Rosa": "11:00 Café con Rosa",
    "16:00 Dentist": "16:00 Dentista",
    "accountant": "contador",
}

LOCALES = dict(en="en_US.UTF-8", es="es_MX.UTF-8")


def translator(language):
    """`t(text)` in that language. An unknown text fails: the test would say it in the wrong one."""
    known = {**ORDERS, **SHOWN}
    return (lambda text: known[text] and text) if language == "en" else known.__getitem__


def orders(language):
    return list(ORDERS) if language == "en" else list(ORDERS.values())
