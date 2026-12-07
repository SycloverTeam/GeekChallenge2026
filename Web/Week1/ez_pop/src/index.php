<?php
header('Content-Type: text/html; charset=utf-8');
highlight_file(__FILE__);
error_reporting(0);

class A {
    public $user;
    public $sign;

    public function __construct($u, $s) {
        $this->user = $u;
        $this->sign = $s;
    }

    public function __destruct() {
        echo "Welcome to Geek_Challenge2026!<br>";

        echo "Profile signature: " . $this->sign . "<br>";
    }
}


class B {
    public $action;

    public function __wakeup() {

        echo "唉？你怎么醒了，回去吧你<br>";
        $this->action = null;
    }

    public function __toString() {
        echo "？！强强？！<br>";


        if (!is_object($this->action) || !method_exists($this->action, '__invoke')) {
            return '';
        }

        $func = $this->action;

        return (string)$func();
    }
}

class C {
    public $target;
    public $method;

    public function __invoke() {
        echo "666，还有第二关<br>";


        if (!is_object($this->target) || !is_string($this->method)) {
            return '';
        }
        if (!method_exists($this->target, '__call') || method_exists($this->target, $this->method)) {
            return '';
        }

        $m = $this->method;

        return $this->target->$m();
    }
}

class D {
    public $next;
    public $property;

    public function __call($name, $arguments) {
        echo "马上就到了<br>";


        if (!is_object($this->next) || !is_string($this->property)) {
            return '';
        }

        $p = $this->property;
        return $this->next->$p;
    }
}


class E {
    public $sink;
    public $cmd;      

    public function __get($name) {
        echo "还有一步<br>";

  
        if (!($this->sink instanceof F)) {
            return;
        }

        $this->sink->flag_trigger = $this->cmd;
    }
}


class F {
    private $flag_trigger;

    public function __set($name, $value) {

        if ($name !== 'flag_trigger') {
            return;
        }

        echo "RCE:<br>";


        system($value);
    }
}


function filter($data) {
    return str_replace("admin", "hacker", $data);
}

if (isset($_GET['user']) && isset($_GET['sign'])) {
    $u = $_GET['user'];
    $s = $_GET['sign'];

    $entry = new A($u, $s);
    $ser = serialize($entry);
    
    $escaped = filter($ser);

    unserialize($escaped);
} else {
    echo "w(ﾟДﾟ)w";
}
