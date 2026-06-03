import socket
import threading
import tkinter as tk
from tkinter import simpledialog, colorchooser, scrolledtext
import pickle
import math
import struct

class WhiteboardClient:
    def __init__(self, host='127.0.0.1', port=5000):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.connect((host, port))

        self.root = tk.Tk()
        self.root.withdraw()
        self.username = simpledialog.askstring("Username", "Enter your username:", parent=self.root)
        if not self.username:
            self.username = "Guest"

        # Send username to server with length prefix
        self.send_msg(pickle.dumps(self.username))

        self.root.deiconify()
        self.root.title(f"Networked Whiteboard - {self.username}")

        # Drawing state variables
        self.old_x = None
        self.old_y = None
        self.current_tool = "pen"  # pen, eraser, line, rect, oval, text, fill_rect, fill_oval, marker, brush
        self.color = "black"
        self.brush_size = 5
        self.text_size = 20

        self.start_x = None
        self.start_y = None
        self.temp_shape = None

        self.setup_ui()
        threading.Thread(target=self.receive_data, daemon=True).start()

        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.root.mainloop()

    def setup_ui(self):
        toolbar = tk.Frame(self.root, pady=5)
        toolbar.pack(side=tk.TOP, fill=tk.X)

        tools = [
            ("Pen", "pen"),
            ("Eraser", "eraser"),
            ("Marker", "marker"),
            ("Brush", "brush"),
            ("Line", "line"),
            ("Rectangle", "rect"),
            ("Oval", "oval"),
            ("Fill Rect", "fill_rect"),
            ("Fill Oval", "fill_oval"),
            ("Text", "text"),
        ]

        for (text, tool) in tools:
            b = tk.Button(toolbar, text=text, command=lambda t=tool: self.select_tool(t))
            b.pack(side=tk.LEFT, padx=2)

        color_btn = tk.Button(toolbar, text="Color", command=self.choose_color)
        color_btn.pack(side=tk.LEFT, padx=10)

        size_frame = tk.Frame(toolbar)
        size_frame.pack(side=tk.LEFT, padx=10)
        tk.Label(size_frame, text="Brush Size").pack()
        self.size_scale = tk.Scale(size_frame, from_=1, to=30, orient=tk.HORIZONTAL, command=self.update_brush_size)
        self.size_scale.set(self.brush_size)
        self.size_scale.pack()

        text_size_frame = tk.Frame(toolbar)
        text_size_frame.pack(side=tk.LEFT, padx=10)
        tk.Label(text_size_frame, text="Text Size").pack()
        self.text_size_scale = tk.Scale(text_size_frame, from_=8, to=72, orient=tk.HORIZONTAL, command=self.update_text_size)
        self.text_size_scale.set(self.text_size)
        self.text_size_scale.pack()

        clear_btn = tk.Button(toolbar, text="Clear", command=self.clear_canvas)
        clear_btn.pack(side=tk.RIGHT, padx=10)

        # Display current tool label
        self.tool_label = tk.Label(toolbar, text=f"Current Tool: {self.current_tool.capitalize()}")
        self.tool_label.pack(side=tk.RIGHT, padx=10)

        self.canvas = tk.Canvas(self.root, bg="white", width=900, height=600)
        self.canvas.pack(side=tk.LEFT)

        chat_frame = tk.Frame(self.root, padx=5, pady=5)
        chat_frame.pack(side=tk.RIGHT, fill=tk.Y)

        self.chat_log = scrolledtext.ScrolledText(chat_frame, state='disabled', width=35, height=40)
        self.chat_log.pack(padx=5, pady=5)

        self.chat_entry = tk.Entry(chat_frame, width=35)
        self.chat_entry.pack(side=tk.LEFT, padx=5, pady=5)

        send_btn = tk.Button(chat_frame, text="Send", command=self.send_chat)
        send_btn.pack(side=tk.LEFT, padx=5, pady=5)

        self.chat_entry.bind("<Return>", lambda event: self.send_chat())

        self.canvas.bind("<ButtonPress-1>", self.on_button_press)
        self.canvas.bind("<B1-Motion>", self.on_move)
        self.canvas.bind("<ButtonRelease-1>", self.on_button_release)

    def update_brush_size(self, val):
        self.brush_size = int(val)

    def update_text_size(self, val):
        self.text_size = int(val)

    def select_tool(self, tool):
        self.current_tool = tool
        # Update tool label
        self.tool_label.config(text=f"Current Tool: {self.current_tool.capitalize()}")
        if tool == "eraser":
            self.color = "white"
        elif tool in ("pen", "marker", "brush"):
            if self.color == "white" or not self.color:
                self.color = "black"

    def choose_color(self):
        c = colorchooser.askcolor(title="Choose color")
        if c and c[1]:
            self.color = c[1]
            if self.current_tool == "eraser":
                self.current_tool = "pen"
                self.tool_label.config(text=f"Current Tool: {self.current_tool.capitalize()}")

    def clear_canvas(self):
        self.canvas.delete("all")
        self.send_msg(pickle.dumps(("clear", self.username)))

    def on_button_press(self, event):
        self.start_x = event.x
        self.start_y = event.y
        self.old_x = event.x
        self.old_y = event.y

        if self.current_tool == "text":
            text = simpledialog.askstring("Text Input", "Enter text:", parent=self.root)
            if text:
                self.canvas.create_text(event.x, event.y, text=text, fill=self.color, font=("Arial", self.text_size))
                self.send_msg(pickle.dumps(("text", self.username, event.x, event.y, text, self.color, self.text_size)))
            self.start_x = None
            self.start_y = None

    def on_move(self, event):
        if self.current_tool in ("pen", "eraser"):
            if self.old_x is not None and self.old_y is not None:
                self.canvas.create_line(self.old_x, self.old_y, event.x, event.y, fill=self.color,
                                        width=self.brush_size, capstyle=tk.ROUND, smooth=True)
                self.send_msg(pickle.dumps(("draw", self.username, self.old_x, self.old_y, event.x, event.y, self.color, self.brush_size)))
                self.old_x = event.x
                self.old_y = event.y
        elif self.current_tool == "marker":
            if self.old_x is not None and self.old_y is not None:
                for offset in range(-2, 3):
                    color = self._lighter_color(self.color, factor=0.5)
                    self.canvas.create_line(self.old_x + offset, self.old_y + offset, event.x + offset, event.y + offset,
                                            fill=color, width=self.brush_size * 2, capstyle=tk.ROUND, smooth=True)
                self.send_msg(pickle.dumps(("marker", self.username, self.old_x, self.old_y, event.x, event.y, self.color, self.brush_size)))
                self.old_x = event.x
                self.old_y = event.y
        elif self.current_tool == "brush":
            if self.old_x is not None and self.old_y is not None:
                dist = math.hypot(event.x - self.old_x, event.y - self.old_y)
                steps = int(dist / (self.brush_size / 2)) + 1
                for i in range(steps):
                    x = int(self.old_x + (event.x - self.old_x) * i / steps)
                    y = int(self.old_y + (event.y - self.old_y) * i / steps)
                    self._draw_soft_circle(x, y, self.brush_size, self.color)
                self.send_msg(pickle.dumps(("brush", self.username, self.old_x, self.old_y, event.x, event.y, self.color, self.brush_size)))
                self.old_x = event.x
                self.old_y = event.y
        elif self.current_tool in ("line", "rect", "oval", "fill_rect", "fill_oval"):
            if self.temp_shape:
                self.canvas.delete(self.temp_shape)
            x1, y1 = self.start_x, self.start_y
            x2, y2 = event.x, event.y
            dash = (4, 2)
            fill = self.color if self.current_tool in ("fill_rect", "fill_oval") else ""
            if self.current_tool == "line":
                self.temp_shape = self.canvas.create_line(x1, y1, x2, y2, fill=self.color, width=self.brush_size, dash=dash)
            elif self.current_tool in ("rect", "fill_rect"):
                self.temp_shape = self.canvas.create_rectangle(x1, y1, x2, y2, outline=self.color,
                                                               width=self.brush_size, fill=fill,
                                                               dash=dash if fill == "" else None)
            elif self.current_tool in ("oval", "fill_oval"):
                self.temp_shape = self.canvas.create_oval(x1, y1, x2, y2, outline=self.color,
                                                          width=self.brush_size, fill=fill,
                                                          dash=dash if fill == "" else None)

    def on_button_release(self, event):
        if self.current_tool in ("line", "rect", "oval", "fill_rect", "fill_oval"):
            if self.temp_shape:
                self.canvas.delete(self.temp_shape)
                self.temp_shape = None
            x1, y1 = self.start_x, self.start_y
            x2, y2 = event.x, event.y
            fill = self.color if self.current_tool in ("fill_rect", "fill_oval") else ""
            if self.current_tool == "line":
                self.canvas.create_line(x1, y1, x2, y2, fill=self.color, width=self.brush_size)
                self.send_msg(pickle.dumps(("draw_line", self.username, x1, y1, x2, y2, self.color, self.brush_size)))
            elif self.current_tool == "rect":
                self.canvas.create_rectangle(x1, y1, x2, y2, outline=self.color, width=self.brush_size)
                self.send_msg(pickle.dumps(("draw_rect", self.username, x1, y1, x2, y2, self.color, self.brush_size)))
            elif self.current_tool == "oval":
                self.canvas.create_oval(x1, y1, x2, y2, outline=self.color, width=self.brush_size)
                self.send_msg(pickle.dumps(("draw_oval", self.username, x1, y1, x2, y2, self.color, self.brush_size)))
            elif self.current_tool == "fill_rect":
                self.canvas.create_rectangle(x1, y1, x2, y2, outline=self.color, fill=self.color, width=self.brush_size)
                self.send_msg(pickle.dumps(("fill_rect", self.username, x1, y1, x2, y2, self.color, self.brush_size)))
            elif self.current_tool == "fill_oval":
                self.canvas.create_oval(x1, y1, x2, y2, outline=self.color, fill=self.color, width=self.brush_size)
                self.send_msg(pickle.dumps(("fill_oval", self.username, x1, y1, x2, y2, self.color, self.brush_size)))
            self.start_x = None
            self.start_y = None

        self.old_x = None
        self.old_y = None

    def _draw_soft_circle(self, x, y, radius, color):
        # Draw soft circle by overlapping small circles with transparency (approx)
        for i in range(radius, 0, -1):
            alpha = int(255 * (i / radius)**2)
            fill_color = color
            self.canvas.create_oval(x - i, y - i, x + i, y + i, fill=fill_color, outline="")

    def _lighter_color(self, hex_color, factor=0.7):
        # Returns a lighter color
        hex_color = hex_color.lstrip("#")
        rgb = [int(hex_color[i:i+2], 16) for i in (0, 2, 4)]
        lighter = [min(255, int(c + (255 - c) * factor)) for c in rgb]
        return "#" + "".join(f"{v:02x}" for v in lighter)

    def send_chat(self):
        message = self.chat_entry.get().strip()
        if message:
            packet = ("chat", self.username, message)
            self.send_msg(pickle.dumps(packet))
            self.chat_entry.delete(0, tk.END)

    def receive_data(self):
        while True:
            try:
                data = self.recv_msg()
                if not data:
                    break
                packet = pickle.loads(data)
                self.handle_packet(packet)
            except Exception as e:
                print(f"[RECEIVE ERROR] {e}")
                break
        self.sock.close()

    def handle_packet(self, packet):
        # Packet structure:
        # For chat: ("chat", username, message)
        # For drawing commands:
        #   ("draw", username, x1, y1, x2, y2, color, width)
        #   ("draw_line", username, x1, y1, x2, y2, color, width)
        #   ("draw_rect", username, x1, y1, x2, y2, color, width)
        #   ("draw_oval", username, x1, y1, x2, y2, color, width)
        #   ("fill_rect", username, x1, y1, x2, y2, color, width)
        #   ("fill_oval", username, x1, y1, x2, y2, color, width)
        #   ("text", username, x, y, text, color, size)
        #   ("marker", username, x1, y1, x2, y2, color, width)
        #   ("brush", username, x1, y1, x2, y2, color, width)
        #   ("clear", username)

        if not packet or len(packet) == 0:
            return
        cmd = packet[0]

        if cmd == "chat":
            _, user, msg = packet
            self.chat_log.config(state=tk.NORMAL)
            self.chat_log.insert(tk.END, f"{user}: {msg}\n")
            self.chat_log.yview(tk.END)
            self.chat_log.config(state=tk.DISABLED)

        elif cmd == "draw":
            _, user, x1, y1, x2, y2, color, width = packet
            self.canvas.create_line(x1, y1, x2, y2, fill=color, width=width, capstyle=tk.ROUND, smooth=True)

        elif cmd == "draw_line":
            _, user, x1, y1, x2, y2, color, width = packet
            self.canvas.create_line(x1, y1, x2, y2, fill=color, width=width)

        elif cmd == "draw_rect":
            _, user, x1, y1, x2, y2, color, width = packet
            self.canvas.create_rectangle(x1, y1, x2, y2, outline=color, width=width)

        elif cmd == "draw_oval":
            _, user, x1, y1, x2, y2, color, width = packet
            self.canvas.create_oval(x1, y1, x2, y2, outline=color, width=width)

        elif cmd == "fill_rect":
            _, user, x1, y1, x2, y2, color, width = packet
            self.canvas.create_rectangle(x1, y1, x2, y2, outline=color, fill=color, width=width)

        elif cmd == "fill_oval":
            _, user, x1, y1, x2, y2, color, width = packet
            self.canvas.create_oval(x1, y1, x2, y2, outline=color, fill=color, width=width)

        elif cmd == "text":
            _, user, x, y, text, color, size = packet
            self.canvas.create_text(x, y, text=text, fill=color, font=("Arial", size))

        elif cmd == "marker":
            _, user, x1, y1, x2, y2, color, width = packet
            # Draw several offset lines for marker effect
            for offset in range(-2, 3):
                color_lighter = self._lighter_color(color, factor=0.5)
                self.canvas.create_line(x1 + offset, y1 + offset, x2 + offset, y2 + offset,
                                        fill=color_lighter, width=width*2, capstyle=tk.ROUND, smooth=True)

        elif cmd == "brush":
            _, user, x1, y1, x2, y2, color, width = packet
            dist = math.hypot(x2 - x1, y2 - y1)
            steps = int(dist / (width / 2)) + 1
            for i in range(steps):
                x = int(x1 + (x2 - x1) * i / steps)
                y = int(y1 + (y2 - y1) * i / steps)
                self._draw_soft_circle(x, y, width, color)

        elif cmd == "clear":
            _, user = packet
            self.canvas.delete("all")
            self.chat_log.config(state=tk.NORMAL)
            self.chat_log.insert(tk.END, f"[Server] Canvas cleared by {user}\n")
            self.chat_log.yview(tk.END)
            self.chat_log.config(state=tk.DISABLED)

    def send_msg(self, data_bytes):
        length = struct.pack('!I', len(data_bytes))
        self.sock.sendall(length + data_bytes)

    def recv_msg(self):
        raw_len = self.recvall(4)
        if not raw_len:
            return None
        msg_len = struct.unpack('!I', raw_len)[0]
        return self.recvall(msg_len)

    def recvall(self, n):
        data = b''
        while len(data) < n:
            packet = self.sock.recv(n - len(data))
            if not packet:
                return None
            data += packet
        return data

    def on_close(self):
        self.sock.close()
        self.root.destroy()


if __name__ == "__main__":
    WhiteboardClient()